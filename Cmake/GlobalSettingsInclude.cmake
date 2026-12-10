# SOH_EXTREME: complete CVAR definitions for non-Windows builds.
# Loaded from the root CMakeLists.txt before any game targets are created.
# Define values immediately so every compile command receives them; unlike
# deferred target modification, this does not depend on target finalization.
include_guard(GLOBAL)
if(CMAKE_SYSTEM_NAME STREQUAL "Linux" OR CMAKE_SYSTEM_NAME STREQUAL "Darwin")
    add_compile_definitions(
        CVAR_PREFIX_RANDOMIZER_ENHANCEMENT=\"gRandoEnhancements\"
        CVAR_PREFIX_RANDOMIZER_SETTING=\"gRandomizer\"
        CVAR_PREFIX_COSMETIC=\"gCosmetics\"
        CVAR_PREFIX_AUDIO=\"gAudioEditor\"
        CVAR_PREFIX_CHEAT=\"gCheats\"
        CVAR_PREFIX_ENHANCEMENT=\"gEnhancements\"
        CVAR_PREFIX_SETTING=\"gSettings\"
        CVAR_PREFIX_WINDOW=\"gWindows\"
        CVAR_PREFIX_TRACKER=\"gTrackers\"
        CVAR_PREFIX_DEVELOPER_TOOLS=\"gDeveloperTools\"
        CVAR_PREFIX_GENERAL=\"gGeneral\"
        CVAR_PREFIX_REMOTE=\"gRemote\"
        CVAR_PREFIX_GAMEPLAY_STATS=\"gGameplayStats\"
        CVAR_PREFIX_TIME_DISPLAY=\"gTimeDisplay\"
        CVAR_VSYNC_ENABLED=\"gVsyncEnabled\"
        CVAR_Z_FIGHTING_MODE=\"gZFightingMode\"
        CVAR_INTERNAL_RESOLUTION=\"gInternalResolution\"
        CVAR_MSAA_VALUE=\"gMSAAValue\"
        CVAR_SDL_WINDOWED_FULLSCREEN=\"gSdlWindowedFullscreen\"
        CVAR_TEXTURE_FILTER=\"gTextureFilter\"
        CVAR_IMGUI_CONTROLLER_NAV=\"gControlNav\"
        CVAR_CONSOLE_WINDOW_OPEN=\"gConsoleEnabled\"
        CVAR_CONTROLLER_CONFIGURATION_WINDOW_OPEN=\"gControllerConfigurationEnabled\"
        CVAR_CONTROLLER_DISCONNECTED_WINDOW_OPEN=\"gControllerDisconnectedWindowEnabled\"
        CVAR_CONTROLLER_REORDERING_WINDOW_OPEN=\"gControllerReorderingWindowEnabled\"
        CVAR_GFX_DEBUGGER_WINDOW_OPEN=\"gGfxDebuggerEnabled\"
        CVAR_STATS_WINDOW_OPEN=\"gStatsEnabled\"
        CVAR_ENABLE_MULTI_VIEWPORTS=\"gEnableMultiViewports\"
        CVAR_LOW_RES_MODE=\"gLowResMode\"
        CVAR_SIMULATED_INPUT_LAG=\"gSimulatedInputLag\"
        CVAR_GAME_OVERLAY_FONT=\"gOverlayFont\"
        CVAR_MENU_BAR_OPEN=\"gOpenMenuBar\"
        CVAR_PREFIX_CONTROLLERS=\"gControllers\"
        CVAR_PREFIX_ADVANCED_RESOLUTION=\"gAdvancedResolution\"
        CVAR_AUDIO_CHANNELS_SETTING=\"gAudioChannelsSetting\"
        CVAR_ALLOW_BACKGROUND_INPUTS=\"gAllowBackgroundInputs\"
        CVAR_SCRIPT_SAFE_LEVEL=\"gScriptSafeLevel\"
    )
endif()
