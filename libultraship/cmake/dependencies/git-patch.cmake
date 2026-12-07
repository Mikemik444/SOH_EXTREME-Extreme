# SOH-EXTREME: portable dependency patch applicator.
# Inputs from FetchContent: patch_file and with_reset.
# IMPORTANT: patch files use LF, but upstream StormLib has CRLF in some files.
# Git's --ignore-whitespace supports this without changing upstream sources.

if(NOT DEFINED patch_file OR NOT EXISTS "${patch_file}")
    message(FATAL_ERROR "Dependency patch file is missing: ${patch_file}")
endif()

function(run_git result_var)
    execute_process(
        COMMAND git ${ARGN}
        RESULT_VARIABLE _rc
        OUTPUT_VARIABLE _out
        ERROR_VARIABLE _err
    )
    set(${result_var} "${_rc}" PARENT_SCOPE)
    set(_git_message "${_out}\n${_err}" PARENT_SCOPE)
endfunction()

message(STATUS "Checking dependency patch ${patch_file}")

# Checking reverse first makes reruns idempotent, including previously patched
# CRLF sources. Use the SAME whitespace mode on check and apply.
run_git(_already apply --reverse --check --ignore-whitespace "${patch_file}")
if(_already EQUAL 0)
    message(STATUS "Dependency patch already applied: ${patch_file}")
    return()
endif()

run_git(_applicable apply --check --ignore-whitespace "${patch_file}")
if(_applicable EQUAL 0)
    run_git(_applied apply --ignore-whitespace "${patch_file}")
    if(_applied EQUAL 0)
        message(STATUS "Successfully applied dependency patch: ${patch_file}")
        return()
    endif()
    message(FATAL_ERROR "Patch application failed: ${patch_file}\n${_git_message}")
endif()

# Do not run 'git reset --hard' automatically: avoid discarding changes in
# dependency checkouts. Show the underlying Git error to diagnose a real drift.
message(FATAL_ERROR
    "Dependency patch does not match its checkout: ${patch_file}\n"
    "${_git_message}\n"
    "The pinned dependency version may have changed, or this checkout may be modified. "
    "Inspect git status in the dependency source checkout before resetting anything."
)
