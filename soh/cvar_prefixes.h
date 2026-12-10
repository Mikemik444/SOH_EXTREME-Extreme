#pragma once

// Cross-platform fallbacks for the game CVAR configuration names.
// The Windows build defines these through CMake; Linux/macOS builds must use
// identical names.  Guards retain any existing command-line overrides.

#ifndef CVAR_PREFIX_RANDOMIZER_ENHANCEMENT
#define CVAR_PREFIX_RANDOMIZER_ENHANCEMENT "gRandoEnhancements"
#endif
#ifndef CVAR_PREFIX_RANDOMIZER_SETTING
#define CVAR_PREFIX_RANDOMIZER_SETTING "gRandomizer"
#endif
#ifndef CVAR_PREFIX_COSMETIC
#define CVAR_PREFIX_COSMETIC "gCosmetics"
#endif
#ifndef CVAR_PREFIX_AUDIO
#define CVAR_PREFIX_AUDIO "gAudioEditor"
#endif
#ifndef CVAR_PREFIX_CHEAT
#define CVAR_PREFIX_CHEAT "gCheats"
#endif
#ifndef CVAR_PREFIX_ENHANCEMENT
#define CVAR_PREFIX_ENHANCEMENT "gEnhancements"
#endif
#ifndef CVAR_PREFIX_SETTING
#define CVAR_PREFIX_SETTING "gSettings"
#endif
#ifndef CVAR_PREFIX_WINDOW
#define CVAR_PREFIX_WINDOW "gWindows"
#endif
#ifndef CVAR_PREFIX_TRACKER
#define CVAR_PREFIX_TRACKER "gTrackers"
#endif
#ifndef CVAR_PREFIX_DEVELOPER_TOOLS
#define CVAR_PREFIX_DEVELOPER_TOOLS "gDeveloperTools"
#endif
#ifndef CVAR_PREFIX_GENERAL
#define CVAR_PREFIX_GENERAL "gGeneral"
#endif
#ifndef CVAR_PREFIX_REMOTE
#define CVAR_PREFIX_REMOTE "gRemote"
#endif
#ifndef CVAR_PREFIX_GAMEPLAY_STATS
#define CVAR_PREFIX_GAMEPLAY_STATS "gGameplayStats"
#endif
#ifndef CVAR_PREFIX_TIME_DISPLAY
#define CVAR_PREFIX_TIME_DISPLAY "gTimeDisplay"
#endif
#ifndef CVAR_VSYNC_ENABLED
#define CVAR_VSYNC_ENABLED "gVsyncEnabled"
#endif
#ifndef CVAR_Z_FIGHTING_MODE
#define CVAR_Z_FIGHTING_MODE "gZFightingMode"
#endif
#ifndef CVAR_INTERNAL_RESOLUTION
#define CVAR_INTERNAL_RESOLUTION "gInternalResolution"
#endif
#ifndef CVAR_MSAA_VALUE
#define CVAR_MSAA_VALUE "gMSAAValue"
#endif
#ifndef CVAR_SDL_WINDOWED_FULLSCREEN
#define CVAR_SDL_WINDOWED_FULLSCREEN "gSdlWindowedFullscreen"
#endif
#ifndef CVAR_TEXTURE_FILTER
#define CVAR_TEXTURE_FILTER "gTextureFilter"
#endif
#ifndef CVAR_IMGUI_CONTROLLER_NAV
#define CVAR_IMGUI_CONTROLLER_NAV "gControlNav"
#endif
#ifndef CVAR_CONSOLE_WINDOW_OPEN
#define CVAR_CONSOLE_WINDOW_OPEN "gConsoleEnabled"
#endif
#ifndef CVAR_CONTROLLER_CONFIGURATION_WINDOW_OPEN
#define CVAR_CONTROLLER_CONFIGURATION_WINDOW_OPEN "gControllerConfigurationEnabled"
#endif
#ifndef CVAR_CONTROLLER_DISCONNECTED_WINDOW_OPEN
#define CVAR_CONTROLLER_DISCONNECTED_WINDOW_OPEN "gControllerDisconnectedWindowEnabled"
#endif
#ifndef CVAR_CONTROLLER_REORDERING_WINDOW_OPEN
#define CVAR_CONTROLLER_REORDERING_WINDOW_OPEN "gControllerReorderingWindowEnabled"
#endif
#ifndef CVAR_GFX_DEBUGGER_WINDOW_OPEN
#define CVAR_GFX_DEBUGGER_WINDOW_OPEN "gGfxDebuggerEnabled"
#endif
#ifndef CVAR_STATS_WINDOW_OPEN
#define CVAR_STATS_WINDOW_OPEN "gStatsEnabled"
#endif
#ifndef CVAR_ENABLE_MULTI_VIEWPORTS
#define CVAR_ENABLE_MULTI_VIEWPORTS "gEnableMultiViewports"
#endif
#ifndef CVAR_LOW_RES_MODE
#define CVAR_LOW_RES_MODE "gLowResMode"
#endif
#ifndef CVAR_SIMULATED_INPUT_LAG
#define CVAR_SIMULATED_INPUT_LAG "gSimulatedInputLag"
#endif
#ifndef CVAR_GAME_OVERLAY_FONT
#define CVAR_GAME_OVERLAY_FONT "gOverlayFont"
#endif
#ifndef CVAR_MENU_BAR_OPEN
#define CVAR_MENU_BAR_OPEN "gOpenMenuBar"
#endif
#ifndef CVAR_PREFIX_CONTROLLERS
#define CVAR_PREFIX_CONTROLLERS "gControllers"
#endif
#ifndef CVAR_PREFIX_ADVANCED_RESOLUTION
#define CVAR_PREFIX_ADVANCED_RESOLUTION "gAdvancedResolution"
#endif
#ifndef CVAR_AUDIO_CHANNELS_SETTING
#define CVAR_AUDIO_CHANNELS_SETTING "gAudioChannelsSetting"
#endif
#ifndef CVAR_ALLOW_BACKGROUND_INPUTS
#define CVAR_ALLOW_BACKGROUND_INPUTS "gAllowBackgroundInputs"
#endif
#ifndef CVAR_SCRIPT_SAFE_LEVEL
#define CVAR_SCRIPT_SAFE_LEVEL "gScriptSafeLevel"
#endif

// Existing SOH_EXTREME CVAR helper macros follow unchanged.


#define CVAR_RANDOMIZER_ENHANCEMENT(var) CVAR_PREFIX_RANDOMIZER_ENHANCEMENT "." var
#define CVAR_RANDOMIZER_SETTING(var) CVAR_PREFIX_RANDOMIZER_SETTING "." var
#define CVAR_COSMETIC(var) CVAR_PREFIX_COSMETIC "." var
#define CVAR_AUDIO(var) CVAR_PREFIX_AUDIO "." var
#define CVAR_CHEAT(var) CVAR_PREFIX_CHEAT "." var
#define CVAR_ENHANCEMENT(var) CVAR_PREFIX_ENHANCEMENT "." var
#define CVAR_SETTING(var) CVAR_PREFIX_SETTING "." var
#define CVAR_WINDOW(var) CVAR_PREFIX_WINDOW "." var
#define CVAR_TRACKER(var) CVAR_PREFIX_TRACKER "." var
#define CVAR_TRACKER_ITEM(var) CVAR_TRACKER("ItemTracker." var)
#define CVAR_TRACKER_CHECK(var) CVAR_TRACKER("CheckTracker." var)
#define CVAR_TRACKER_ENTRANCE(var) CVAR_TRACKER("EntranceTracker." var)
#define CVAR_TRACKER_HINT(var) CVAR_TRACKER("HintTracker." var)
#define CVAR_DEVELOPER_TOOLS(var) CVAR_PREFIX_DEVELOPER_TOOLS "." var
#define CVAR_GENERAL(var) CVAR_PREFIX_GENERAL "." var
#define CVAR_REMOTE(var) CVAR_PREFIX_REMOTE "." var
#define CVAR_REMOTE_CROWD_CONTROL(var) CVAR_REMOTE("CrowdControl." var)
#define CVAR_REMOTE_SAIL(var) CVAR_REMOTE("Sail." var)
#define CVAR_REMOTE_ANCHOR(var) CVAR_REMOTE("Anchor." var)
#define CVAR_REMOTE_ARCHIPELAGO(var) CVAR_REMOTE("Archipelago." var)
#define CVAR_GAMEPLAY_STATS(var) CVAR_PREFIX_GAMEPLAY_STATS "." var
#define CVAR_TIME_DISPLAY(var) CVAR_PREFIX_TIME_DISPLAY "." var
