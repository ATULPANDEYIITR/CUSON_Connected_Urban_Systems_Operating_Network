cmake_minimum_required(VERSION 3.20)

project(CUSON_Connected_Urban_Systems_Operating_Network VERSION 1.2.0 LANGUAGES CXX)

add_executable(cuson main.cpp)
target_compile_features(cuson PRIVATE cxx_std_17)

if(MSVC)
    target_compile_options(cuson PRIVATE /W4 /permissive-)
else()
    target_compile_options(cuson PRIVATE -Wall -Wextra -Wpedantic)
endif()

include(CTest)
if(BUILD_TESTING)
    add_test(NAME cuson_help COMMAND cuson --help)
    add_test(NAME cuson_version COMMAND cuson --version)
    set_tests_properties(cuson_version PROPERTIES PASS_REGULAR_EXPRESSION "1.2.0")
    add_test(NAME cuson_json_output COMMAND cuson --json)
    set_tests_properties(cuson_json_output PROPERTIES PASS_REGULAR_EXPRESSION "Connected city baseline")
endif()

include(GNUInstallDirs)
install(TARGETS cuson RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
