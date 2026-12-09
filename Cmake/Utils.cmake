# SOH-EXTREME: case-sensitive directory compatibility.
#
# The main project's historical CMakeLists.txt references CMake/Utils.cmake,
# while the original helper lives at Cmake/Utils.cmake. Linux and macOS
# distinguish these spellings. Windows does not.
#
# On case-sensitive systems include the original project file unchanged.
# When the two spellings refer to the same file (Windows), load the identical
# shared libultraship helper instead, avoiding recursive self-inclusion.
# The root and libultraship versions have identical common utility macros.
if(CMAKE_SYSTEM_NAME STREQUAL "Windows")
    include("${CMAKE_CURRENT_LIST_DIR}/../libultraship/cmake/Utils.cmake")
else()
    include("${CMAKE_CURRENT_LIST_DIR}/../Cmake/Utils.cmake")
endif()

# Keep the original project's Visual Studio settings, not the subproject's.
set(DEFAULT_CXX_PROPS "${CMAKE_CURRENT_LIST_DIR}/../Cmake/DefaultCXX.cmake")
