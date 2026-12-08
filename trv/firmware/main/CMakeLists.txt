idf_component_register(SRCS "app_main.cpp" "display.c" "sensors.c" "valve.c"
                       PRIV_INCLUDE_DIRS  "." "${ESP_MATTER_PATH}/examples/common/utils"
                       WHOLE_ARCHIVE)

target_compile_options(${COMPONENT_LIB} PRIVATE "-DCHIP_HAVE_CONFIG_H")

find_program(CARGO_EXECUTABLE cargo REQUIRED)
get_filename_component(TRV_REPO_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
if(DEFINED ENV{CARGO_TARGET_DIR} AND NOT "$ENV{CARGO_TARGET_DIR}" STREQUAL "")
    set(TRV_CARGO_TARGET_DIR "$ENV{CARGO_TARGET_DIR}")
    if(NOT IS_ABSOLUTE "${TRV_CARGO_TARGET_DIR}")
        get_filename_component(TRV_CARGO_TARGET_DIR "${TRV_REPO_ROOT}/${TRV_CARGO_TARGET_DIR}" ABSOLUTE)
    endif()
else()
    set(TRV_CARGO_TARGET_DIR "${TRV_REPO_ROOT}/target")
endif()
set(TRV_RUST_ARCHIVE "${TRV_CARGO_TARGET_DIR}/riscv32imac-unknown-none-elf/release/libtrv_firmware.a")
add_custom_target(trv_rust_build
    COMMAND "${CARGO_EXECUTABLE}" build --locked --manifest-path "${TRV_REPO_ROOT}/Cargo.toml"
            --package trv-firmware --target riscv32imac-unknown-none-elf
            --target-dir "${TRV_CARGO_TARGET_DIR}" --release
    WORKING_DIRECTORY "${TRV_REPO_ROOT}"
    BYPRODUCTS "${TRV_RUST_ARCHIVE}"
    COMMENT "Building TRV Rust firmware")
add_library(trv_firmware_rust STATIC IMPORTED GLOBAL)
set_target_properties(trv_firmware_rust PROPERTIES IMPORTED_LOCATION "${TRV_RUST_ARCHIVE}")
add_dependencies(trv_firmware_rust trv_rust_build)
target_link_libraries(${COMPONENT_LIB} PRIVATE trv_firmware_rust)
