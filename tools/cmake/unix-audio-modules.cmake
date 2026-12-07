# Injected by CMAKE_PROJECT_TOP_LEVEL_INCLUDES on native Linux/macOS builds.
# Enables the bundled pkg-config discovery modules before the project's
# find_package(Ogg/Vorbis/Opus/OpusFile) calls.
list(PREPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_LIST_DIR}/find-modules")
