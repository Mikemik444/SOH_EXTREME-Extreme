#include "TrackerWorker.h"
#include <algorithm>
#include <cwchar>
#include <cwctype>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

#if !defined(_WIN32)
#include <cerrno>
#include <csignal>
#include <cstring>
#include <cstdlib>
#include <fcntl.h>
#include <spawn.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#if defined(__APPLE__)
#include <crt_externs.h>
#else
extern char **environ;
#endif
#endif

#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#if defined(_MSC_VER)
#pragma comment(lib, "Advapi32.lib")
#endif
#endif

namespace SohExtreme {
struct TrackerWorker::Impl {
    std::string runtime;
#if defined(_WIN32)
    HANDLE process = nullptr;
    HANDLE job = nullptr;
#else
    pid_t process = -1;
#endif
};
TrackerWorker::TrackerWorker() : impl(std::make_unique<Impl>()) {}
TrackerWorker::~TrackerWorker() { Stop(); }
const std::string& TrackerWorker::RuntimePath() const { return impl->runtime; }

#if defined(_WIN32)
namespace {
struct Handle {
    HANDLE value = nullptr;
    explicit Handle(HANDLE h = nullptr) : value(h) {}
    ~Handle() { if (value && value != INVALID_HANDLE_VALUE) CloseHandle(value); }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    HANDLE Release() { HANDLE h = value; value = nullptr; return h; }
    bool Valid() const { return value && value != INVALID_HANDLE_VALUE; }
};
std::wstring Wide(const std::string& s) {
    if (s.empty()) return {};
    const int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s.data(), static_cast<int>(s.size()), nullptr, 0);
    if (!n) return {};
    std::wstring out(n, L'\0');
    MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s.data(), static_cast<int>(s.size()), out.data(), n);
    return out;
}
std::string Utf8(const std::wstring& s) {
    if (s.empty()) return {};
    const int n = WideCharToMultiByte(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0, nullptr, nullptr);
    std::string out(n, '\0');
    WideCharToMultiByte(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), out.data(), n, nullptr, nullptr);
    return out;
}
std::wstring Env(const wchar_t* name) {
    const DWORD n = GetEnvironmentVariableW(name, nullptr, 0);
    if (!n || n > 32768) return {};
    std::wstring out(n, L'\0');
    const DWORD read = GetEnvironmentVariableW(name, out.data(), n);
    if (!read || read >= n) return {};
    out.resize(read);
    return out;
}
std::wstring RegistryString(HKEY root, const std::wstring& key, const wchar_t* value, REGSAM view) {
    HKEY handle = nullptr;
    if (RegOpenKeyExW(root, key.c_str(), 0, KEY_READ | view, &handle) != ERROR_SUCCESS) return {};
    DWORD bytes = 0, type = 0;
    LSTATUS status = RegQueryValueExW(handle, value, nullptr, &type, nullptr, &bytes);
    std::wstring out;
    if (status == ERROR_SUCCESS && (type == REG_SZ || type == REG_EXPAND_SZ) && bytes <= 65536) {
        out.resize(bytes / sizeof(wchar_t) + 1, L'\0');
        if (RegQueryValueExW(handle, value, nullptr, &type, reinterpret_cast<BYTE*>(out.data()), &bytes) != ERROR_SUCCESS)
            out.clear();
        if (!out.empty()) out.resize(wcsnlen(out.c_str(), out.size()));
    }
    RegCloseKey(handle);
    if (!out.empty() && type == REG_EXPAND_SZ) {
        const DWORD n = ExpandEnvironmentStringsW(out.c_str(), nullptr, 0);
        if (n && n <= 32768) {
            std::wstring expanded(n, L'\0');
            if (ExpandEnvironmentStringsW(out.c_str(), expanded.data(), n) == n) {
                expanded.resize(n - 1); out = std::move(expanded);
            }
        }
    }
    return out;
}
std::wstring ExeInCommand(std::wstring command) {
    const auto first = command.find_first_not_of(L" \t");
    if (first == std::wstring::npos) return {};
    command.erase(0, first);
    if (command.front() == L'"') {
        const auto end = command.find(L'"', 1);
        return end == std::wstring::npos ? L"" : command.substr(1, end - 1);
    }
    std::wstring lower = command;
    std::transform(lower.begin(), lower.end(), lower.begin(), ::towlower);
    const auto end = lower.find(L".exe");
    return end == std::wstring::npos ? L"" : command.substr(0, end + 4);
}
void AddCandidate(std::vector<std::filesystem::path>& out, const std::wstring& path) {
    if (path.empty()) return;
    std::filesystem::path p(path);
    // Only known AP launchers are executable candidates. An installer DisplayIcon
    // or URL association may name another AP component; use its directory only.
    std::wstring name = p.filename().wstring();
    std::transform(name.begin(), name.end(), name.begin(), ::towlower);
    if (name == L"archipelagolauncherdebug.exe" || name == L"archipelagolauncher.exe") out.push_back(p);
    if (name.size() >= 4 && name.substr(name.size() - 4) == L".exe") p = p.parent_path();
    out.push_back(p / L"ArchipelagoLauncherDebug.exe");
    out.push_back(p / L"ArchipelagoLauncher.exe");
}
void AddDriveCandidates(std::vector<std::filesystem::path>& out, const std::filesystem::path& root) {
    // Portable installs have no registry entry. Check common locations on every
    // local drive without recursively scanning disks on the game's UI thread.
    for (const auto* folder : {L"Archipelago", L"Games\\Archipelago", L"Programs\\Archipelago",
                               L"Applications\\Archipelago", L"ProgramData\\Archipelago",
                               L"Program Files\\Archipelago", L"Program Files (x86)\\Archipelago"}) {
        AddCandidate(out, (root / folder).wstring());
    }
}
void AddPathCandidates(std::vector<std::filesystem::path>& out) {
    const auto searchPath = Env(L"PATH");
    if (!searchPath.empty()) {
        for (const auto* name : {L"ArchipelagoLauncherDebug.exe", L"ArchipelagoLauncher.exe"}) {
            std::wstring found(32768, L'\0');
            const DWORD length = SearchPathW(searchPath.c_str(), name, nullptr,
                                         static_cast<DWORD>(found.size()), found.data(), nullptr);
            if (length && length < found.size()) {
                found.resize(length); AddCandidate(out, found);
            }
        }
    }
}
bool HasManagedWorld(const std::filesystem::path& directory) {
    // A missing/old world must not fall through the AP Launcher to its GUI.
    // ZIP central-directory filenames are uncompressed, so presence of the
    // worker module can be checked without another ZIP/runtime dependency.
    for (const auto* folder : {L"custom_worlds", L"worlds"}) {
        const auto base = directory / folder;
        std::error_code error;
        if (std::filesystem::is_regular_file(base / L"soh_extreme" / L"TrackerWorker.py", error)) return true;
        std::filesystem::directory_iterator it(base, error), end;
        for (; !error && it != end; it.increment(error)) {
            const auto path = it->path();
            // APWorld filenames can be renamed or contain any release label.
            // Detect the worker module inside the archive, never its filename
            // or the game/APWorld version number.
            if (path.extension() != L".apworld") continue;
            std::ifstream file(path, std::ios::binary);
            if (!file) continue;
            file.seekg(0, std::ios::end);
            const auto length = file.tellg();
            if (length <= 0 || length > 33554432) continue;
            const auto tailSize = static_cast<std::streamoff>(std::min<std::streamoff>(length, 1048576));
            file.seekg(-tailSize, std::ios::end);
            std::string tail(static_cast<size_t>(tailSize), '\0');
            if (file.read(tail.data(), static_cast<std::streamsize>(tail.size())) &&
                tail.find("soh_extreme/TrackerWorker.py") != std::string::npos) return true;
        }
    }
    return false;
}
std::filesystem::path FindRuntime(const std::string& hint) {
    std::vector<std::filesystem::path> candidates;
    AddCandidate(candidates, Wide(hint));
    // An explicitly selected path takes priority and never silently selects a
    // different installation when invalid (its installed worlds may differ).
    if (hint.empty()) {
        AddCandidate(candidates, Env(L"SOH_EXTREME_AP_PATH"));
        for (const HKEY root : {HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE}) {
            for (const REGSAM view : {KEY_WOW64_64KEY, KEY_WOW64_32KEY}) {
                AddCandidate(candidates, RegistryString(root,
                    L"Software\\Microsoft\\Windows\\CurrentVersion\\App Paths\\ArchipelagoLauncher.exe", nullptr, view));
                AddCandidate(candidates, ExeInCommand(RegistryString(root,
                    L"Software\\Classes\\archipelago\\shell\\open\\command", nullptr, view)));
                const std::wstring uninstall = L"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall";
                HKEY parent = nullptr;
                if (RegOpenKeyExW(root, uninstall.c_str(), 0, KEY_READ | view, &parent) == ERROR_SUCCESS) {
                    for (DWORD i = 0; i < 4096; ++i) {
                        wchar_t name[256]; DWORD count = 256;
                        const LSTATUS status = RegEnumKeyExW(parent, i, name, &count, nullptr, nullptr, nullptr, nullptr);
                        if (status == ERROR_NO_MORE_ITEMS) break;
                        if (status != ERROR_SUCCESS) continue;
                        const std::wstring key = uninstall + L"\\" + std::wstring(name, count);
                        const auto display = RegistryString(root, key, L"DisplayName", view);
                        if (display.rfind(L"Archipelago", 0) != 0) continue;
                        AddCandidate(candidates, RegistryString(root, key, L"InstallLocation", view));
                        AddCandidate(candidates, ExeInCommand(RegistryString(root, key, L"DisplayIcon", view)));
                    }
                    RegCloseKey(parent);
                }
            }
        }
        for (const wchar_t* variable : {L"ProgramData", L"ProgramFiles", L"ProgramFiles(x86)"}) {
            const auto path = Env(variable);
            if (!path.empty()) AddCandidate(candidates, (std::filesystem::path(path) / L"Archipelago").wstring());
        }
        const auto local = Env(L"LOCALAPPDATA");
        if (!local.empty()) {
            AddCandidate(candidates, (std::filesystem::path(local) / L"Programs" / L"Archipelago").wstring());
            AddCandidate(candidates, (std::filesystem::path(local) / L"Archipelago").wstring());
        }
        AddPathCandidates(candidates);
        const DWORD drives = GetLogicalDrives();
        for (unsigned int index = 0; index < 26; ++index) {
            if (!(drives & (DWORD(1) << index))) continue;
            std::wstring root = L"A:\\";
            root[0] += static_cast<wchar_t>(index);
            const UINT type = GetDriveTypeW(root.c_str());
            if (type == DRIVE_FIXED || type == DRIVE_REMOVABLE) AddDriveCandidates(candidates, root);
        }
        std::wstring exe(32768, L'\0');
        const DWORD len = GetModuleFileNameW(nullptr, exe.data(), static_cast<DWORD>(exe.size()));
        if (len && len < exe.size()) {
            exe.resize(len); AddCandidate(candidates, std::filesystem::path(exe).parent_path().wstring());
        }
    }
    std::filesystem::path firstInstalled;
    for (const auto& candidate : candidates) {
        std::error_code error;
        if (!candidate.is_absolute() || !std::filesystem::is_regular_file(candidate, error)) continue;
        if (firstInstalled.empty()) firstInstalled = candidate;
        if (HasManagedWorld(candidate.parent_path())) return candidate;
    }
    return firstInstalled;
}
std::string WinError(const char* step) {
    return std::string(step) + " (Windows error " + std::to_string(GetLastError()) + ").";
}
} // namespace
#endif

#if !defined(_WIN32)
namespace {
namespace fs = std::filesystem;

// No shell commands are constructed. Every candidate is a normal filesystem
// path. This also accepts a virtualenv-backed Python source checkout.
void AddRuntimePosix(std::vector<fs::path>& candidates, const fs::path& candidate) {
    if (candidate.empty()) return;
    candidates.push_back(candidate);
    candidates.push_back(candidate / "Launcher.py");
    candidates.push_back(candidate / "ArchipelagoLauncher");
    candidates.push_back(candidate / "ArchipelagoLauncherDebug");
    candidates.push_back(candidate / "Contents" / "MacOS" / "ArchipelagoLauncher");
    candidates.push_back(candidate / "Contents" / "MacOS" / "Archipelago");
    candidates.push_back(candidate / "Archipelago.app" / "Contents" / "MacOS" / "ArchipelagoLauncher");
}

fs::path PosixHome() {
    if (const char* home = std::getenv("HOME")) return fs::path(home);
    return {};
}

fs::path FindRuntimePosix(const std::string& hint) {
    std::vector<fs::path> candidates;
    if (!hint.empty()) AddRuntimePosix(candidates, fs::path(hint));
    else {
        if (const char* custom = std::getenv("SOH_EXTREME_AP_PATH"))
            AddRuntimePosix(candidates, fs::path(custom));
        std::error_code ec;
        AddRuntimePosix(candidates, fs::current_path(ec));
        const fs::path home = PosixHome();
        if (!home.empty()) {
            AddRuntimePosix(candidates, home / "Archipelago");
            AddRuntimePosix(candidates, home / "Applications" / "Archipelago");
            AddRuntimePosix(candidates, home / ".local" / "share" / "Archipelago");
            AddRuntimePosix(candidates, home / "Library" / "Application Support" / "Archipelago");
        }
        AddRuntimePosix(candidates, "/opt/Archipelago");
        AddRuntimePosix(candidates, "/usr/local/share/Archipelago");
    }
    for (const auto& candidate : candidates) {
        std::error_code ec;
        if (fs::is_regular_file(candidate, ec) &&
            (candidate.filename() == "Launcher.py" ||
             candidate.filename() == "ArchipelagoLauncher" ||
             candidate.filename() == "ArchipelagoLauncherDebug" ||
             candidate.filename() == "Archipelago"))
            return fs::absolute(candidate, ec);
    }
    return {};
}

bool HasWorkerInDirectory(const fs::path& directory) {
    std::error_code ec;
    for (const char* prefix : {"custom_worlds", "worlds"}) {
        const fs::path base = directory / prefix;
        if (fs::is_regular_file(base / "soh_extreme" / "TrackerWorker.py", ec)) return true;
        fs::directory_iterator it(base, ec), end;
        for (; !ec && it != end; it.increment(ec)) {
            const auto path = it->path();
            if (path.extension() != ".apworld" || !fs::is_regular_file(path, ec)) continue;
            const auto size = fs::file_size(path, ec);
            if (ec || !size || size > 33554432) continue;
            std::ifstream file(path, std::ios::binary);
            if (!file) continue;
            const auto tailSize = std::min<uintmax_t>(size, 1048576);
            file.seekg(static_cast<std::streamoff>(size - tailSize), std::ios::beg);
            std::string tail(static_cast<size_t>(tailSize), '\0');
            if (file.read(tail.data(), static_cast<std::streamsize>(tail.size())) &&
                tail.find("soh_extreme/TrackerWorker.py") != std::string::npos)
                return true;
        }
    }
    return false;
}

bool HasManagedWorldPosix(const fs::path& runtime) {
    if (HasWorkerInDirectory(runtime.parent_path())) return true;
    const fs::path home = PosixHome();
    if (!home.empty()) {
        if (HasWorkerInDirectory(home / ".local" / "share" / "Archipelago") ||
            HasWorkerInDirectory(home / ".config" / "Archipelago") ||
            HasWorkerInDirectory(home / "Library" / "Application Support" / "Archipelago"))
            return true;
    }
    if (const char* xdg = std::getenv("XDG_DATA_HOME"))
        if (HasWorkerInDirectory(fs::path(xdg) / "Archipelago")) return true;
    return false;
}

std::string PosixError(const char* step, int code) {
    return std::string(step) + ": " + std::strerror(code) + ".";
}

struct ScopedFd {
    int fd = -1;
    ScopedFd() = default;
    explicit ScopedFd(int value) : fd(value) {}
    ~ScopedFd() { if (fd >= 0) close(fd); }
    ScopedFd(const ScopedFd&) = delete;
    ScopedFd& operator=(const ScopedFd&) = delete;
};

struct SpawnConfig {
    posix_spawn_file_actions_t actions{};
    posix_spawnattr_t attributes{};
    bool actionsValid = false, attributesValid = false;
    ~SpawnConfig() {
        if (actionsValid) posix_spawn_file_actions_destroy(&actions);
        if (attributesValid) posix_spawnattr_destroy(&attributes);
    }
};

char* const* PosixEnvironment() {
#if defined(__APPLE__)
    return *_NSGetEnviron();
#else
    return environ;
#endif
}

std::string TrackerExitError(int code) {
    switch (code) {
        case 20: return "AP tracker startup data was invalid.";
        case 21: return "The SOH-EXTREME APWorld is missing its bundled tracker engine.";
        case 22: return "The AP tracker could not authenticate. Check the server, slot and password.";
        case 23: return "The AP evaluator could not reconstruct this slot. See its tracker log.";
        default: return "The AP tracker stopped (exit " + std::to_string(code) + ").";
    }
}
} // namespace
#endif

std::string TrackerWorker::DetectRuntimePath() {
#if defined(_WIN32)
    try {
        return Utf8(FindRuntime("").wstring());
    } catch (const std::exception&) {
        return {};
    }
#else
    try { return FindRuntimePosix("").string(); }
    catch (const std::exception&) { return {}; }
#endif
}

bool TrackerWorker::Start(const std::string& runtimeHint, const std::string& bootstrapJson, std::string& error, bool native) {
    Stop();
    if (bootstrapJson.empty() || bootstrapJson.size() > 16000 || bootstrapJson.find('\n') != std::string::npos) {
        error = "Invalid AP tracker startup configuration."; return false;
    }
#if defined(_WIN32)
    try {
        const auto runtime = FindRuntime(runtimeHint);
        if (runtime.empty()) {
            error = "Archipelago runtime not found. Set its installation folder below, then restart the AP tracker.";
            return false;
        }
        if (!HasManagedWorld(runtime.parent_path())) {
            error = "Install a SOH-EXTREME APWorld with in-game Check Finder support in this Archipelago installation. "
                    "Its release number does not need to match the game.";
            return false;
        }
        SECURITY_ATTRIBUTES sa{sizeof(SECURITY_ATTRIBUTES), nullptr, TRUE};
        HANDLE readRaw = nullptr, writeRaw = nullptr;
        if (!CreatePipe(&readRaw, &writeRaw, &sa, 65536)) { error = WinError("Create tracker input pipe"); return false; }
        Handle read(readRaw), write(writeRaw);
        if (!SetHandleInformation(write.value, HANDLE_FLAG_INHERIT, 0)) { error = WinError("Protect tracker input"); return false; }
        Handle nullOut(CreateFileW(L"NUL", GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, OPEN_EXISTING, 0, nullptr));
        if (!nullOut.Valid()) { error = WinError("Open tracker output sink"); return false; }
        Handle job(CreateJobObjectW(nullptr, nullptr));
        if (!job.Valid()) { error = WinError("Create tracker job"); return false; }
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION limit{};
        limit.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        if (!SetInformationJobObject(job.value, JobObjectExtendedLimitInformation, &limit, sizeof(limit))) {
            error = WinError("Set tracker lifetime"); return false;
        }
        SIZE_T bytes = 0;
        InitializeProcThreadAttributeList(nullptr, 1, 0, &bytes);
        if (!bytes) { error = WinError("Measure tracker handle list"); return false; }
        std::vector<unsigned char> storage(bytes);
        auto attrs = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(storage.data());
        if (!InitializeProcThreadAttributeList(attrs, 1, 0, &bytes)) { error = WinError("Initialize tracker handle list"); return false; }
        struct AttributeCleanup { LPPROC_THREAD_ATTRIBUTE_LIST p; ~AttributeCleanup() { DeleteProcThreadAttributeList(p); } } cleanup{attrs};
        HANDLE inherited[] = {read.value, nullOut.value};
        if (!UpdateProcThreadAttribute(attrs, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, inherited, sizeof(inherited), nullptr, nullptr)) {
            error = WinError("Restrict tracker inherited handles"); return false;
        }
        STARTUPINFOEXW startup{};
        startup.StartupInfo.cb = sizeof(startup);
        startup.StartupInfo.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
        startup.StartupInfo.wShowWindow = SW_HIDE;
        startup.StartupInfo.hStdInput = read.value;
        startup.StartupInfo.hStdOutput = startup.StartupInfo.hStdError = nullOut.value;
        startup.lpAttributeList = attrs;
        const auto executable = runtime.wstring();
        const wchar_t* component = native ? L"SOH-EXTREME Game Finder" : L"SOH-EXTREME Universal Tracker";
        std::wstring command = L"\"" + executable + L"\" \"" + component + L"\" -- --game-owned --nogui";
        PROCESS_INFORMATION process{};
        // Never invoke cmd.exe/ShellExecute or expose password/server/slot in the
        // command line. Only the private inherited pipe carries credentials.
        if (!CreateProcessW(executable.c_str(), command.data(), nullptr, nullptr, TRUE,
                            CREATE_NO_WINDOW | CREATE_SUSPENDED | EXTENDED_STARTUPINFO_PRESENT,
                            nullptr, runtime.parent_path().wstring().c_str(), &startup.StartupInfo, &process)) {
            error = WinError("Start Archipelago tracker runtime"); return false;
        }
        Handle child(process.hProcess), thread(process.hThread);
        if (!AssignProcessToJobObject(job.value, child.value)) {
            error = WinError("Attach tracker to game lifetime"); TerminateProcess(child.value, 1); return false;
        }
        // Configuration is smaller than the dedicated pipe buffer: no game-thread
        // wait for the Python interpreter to start or evaluate any rules.
        const std::string message = bootstrapJson + "\n";
        DWORD written = 0;
        if (!WriteFile(write.value, message.data(), static_cast<DWORD>(message.size()), &written, nullptr) || written != message.size()) {
            error = WinError("Send tracker startup configuration"); return false;
        }
        if (ResumeThread(thread.value) == static_cast<DWORD>(-1)) { error = WinError("Resume tracker runtime"); return false; }
        impl->process = child.Release(); impl->job = job.Release(); impl->runtime = Utf8(executable);
        error.clear(); return true;
    } catch (const std::exception&) {
        error = "Unable to resolve the Archipelago runtime path."; return false;
    }
#else
    try {
        const fs::path runtime = FindRuntimePosix(runtimeHint);
        if (runtime.empty()) {
            error = "Archipelago runtime not found. Select its Launcher.py or ArchipelagoLauncher path.";
            return false;
        }
        if (!HasManagedWorldPosix(runtime)) {
            error = "Install the SOH-EXTREME APWorld with tracker support in this Archipelago installation.";
            return false;
        }
        int sockets[2];
        if (socketpair(AF_UNIX, SOCK_STREAM, 0, sockets) != 0) {
            error = PosixError("Create tracker input socket", errno); return false;
        }
        ScopedFd input(sockets[0]), childInput(sockets[1]);
        // No process-wide SIGPIPE changes: the socket's send is safely guarded.
#if defined(__APPLE__)
        const int noSigPipe = 1;
        if (setsockopt(input.fd, SOL_SOCKET, SO_NOSIGPIPE, &noSigPipe, sizeof(noSigPipe)) != 0) {
            error = PosixError("Protect tracker input socket", errno); return false;
        }
#endif
        SpawnConfig config;
        int rc = posix_spawn_file_actions_init(&config.actions);
        if (rc != 0) { error = PosixError("Initialize tracker descriptors", rc); return false; }
        config.actionsValid = true;
        rc = posix_spawnattr_init(&config.attributes);
        if (rc != 0) { error = PosixError("Initialize tracker process", rc); return false; }
        config.attributesValid = true;
        rc = posix_spawnattr_setflags(&config.attributes, POSIX_SPAWN_SETPGROUP);
        if (rc == 0) rc = posix_spawnattr_setpgroup(&config.attributes, 0);
        if (rc == 0) rc = posix_spawn_file_actions_adddup2(&config.actions, childInput.fd, STDIN_FILENO);
        if (rc == 0) rc = posix_spawn_file_actions_addclose(&config.actions, childInput.fd);
        if (rc == 0) rc = posix_spawn_file_actions_addclose(&config.actions, input.fd);
        if (rc == 0) rc = posix_spawn_file_actions_addopen(&config.actions, STDOUT_FILENO, "/dev/null", O_WRONLY, 0);
        if (rc == 0) rc = posix_spawn_file_actions_addopen(&config.actions, STDERR_FILENO, "/dev/null", O_WRONLY, 0);
        if (rc != 0) { error = PosixError("Prepare tracker process", rc); return false; }

        const bool pythonScript = runtime.filename() == "Launcher.py";
        std::string program = runtime.string();
        if (pythonScript) {
            if (const char* overridePython = std::getenv("SOH_EXTREME_AP_PYTHON"))
                program = overridePython;
            else {
                std::error_code ec;
                const auto venv = runtime.parent_path() / ".venv" / "bin" / "python3";
                program = fs::is_regular_file(venv, ec) ? venv.string() : "python3";
            }
        }
        std::vector<std::string> args{program};
        if (pythonScript) { args.push_back("-u"); args.push_back(runtime.string()); }
        args.insert(args.end(), {native ? "SOH-EXTREME Game Finder" : "SOH-EXTREME Universal Tracker", "--", "--game-owned", "--nogui"});
        std::vector<char*> argv;
        for (auto& arg : args) argv.push_back(arg.data());
        argv.push_back(nullptr);
        pid_t pid = -1;
        rc = posix_spawnp(&pid, program.c_str(), &config.actions, &config.attributes,
                          argv.data(), PosixEnvironment());
        if (rc != 0) { error = PosixError("Start Archipelago tracker runtime", rc); return false; }
        childInput.fd = -1; // Do not retain the child's input endpoint in the game.
        close(sockets[1]);
        const std::string message = bootstrapJson + "\n";
        size_t written = 0;
        while (written < message.size()) {
            const ssize_t sent = send(input.fd, message.data() + written, message.size() - written,
#if defined(__APPLE__)
                                      0
#else
                                      MSG_NOSIGNAL
#endif
            );
            if (sent < 0 && errno == EINTR) continue;
            if (sent <= 0) {
                error = PosixError("Send tracker startup configuration", sent < 0 ? errno : EPIPE);
                kill(-pid, SIGKILL);
                int status;
                while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {}
                return false;
            }
            written += static_cast<size_t>(sent);
        }
        impl->process = pid;
        impl->runtime = runtime.string();
        error.clear(); return true;
    } catch (const std::exception&) {
        error = "Unable to resolve or start the Archipelago runtime.";
        return false;
    }
#endif
}

bool TrackerWorker::IsRunning(std::string& error) {
#if defined(_WIN32)
    if (!impl->process) return false;
    DWORD code = 0;
    if (!GetExitCodeProcess(impl->process, &code)) { error = WinError("Read tracker process state"); Stop(); return false; }
    if (code == STILL_ACTIVE) return true;
    switch (code) {
        case 20: error = "AP tracker startup data was invalid."; break;
        case 21: error = "The SOH-EXTREME APWorld is missing its bundled tracker engine. Reinstall the complete SOH-EXTREME APWorld."; break;
        case 22: error = "The AP tracker could not authenticate. Check the game's server, slot and password."; break;
        case 23: error = "The AP evaluator could not reconstruct this slot. See Archipelago's SOH-EXTREME-InGameTracker log."; break;
        default: error = "The AP tracker stopped (exit " + std::to_string(code) + "). See SOH-EXTREME-InGameTracker.log for the actual error."; break;
    }
    Stop();
#else
    if (impl->process <= 0) return false;
    int status = 0;
    pid_t finished;
    do { finished = waitpid(impl->process, &status, WNOHANG); }
    while (finished < 0 && errno == EINTR);
    if (finished == 0) return true;
    // Child has exited/reaped; never signal a possibly recycled PID.
    impl->process = -1;
    error = finished < 0 ? "AP tracker process is no longer available." :
        WIFEXITED(status) ? TrackerExitError(WEXITSTATUS(status)) :
        "AP tracker terminated unexpectedly.";
#endif
    return false;
}
void TrackerWorker::Stop() {
#if defined(_WIN32)
    // The job contains only our child process tree. Closing it cannot close the
    // user's Launcher/UT windows or another game instance's worker.
    if (impl->job) { CloseHandle(impl->job); impl->job = nullptr; }
    if (impl->process) { CloseHandle(impl->process); impl->process = nullptr; }
#else
    if (impl->process > 0) {
        const pid_t pid = impl->process;
        impl->process = -1;
        // The worker is its own process group, so any child it started is
        // stopped with the game without touching independent AP launchers.
        kill(-pid, SIGKILL);
        int status = 0;
        while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {}
    }
#endif
}
} // namespace SohExtreme
