idf_component_register(
    SRCS "board.c" "display.c" "sensors.c" "valve.c"
    INCLUDE_DIRS "."
    PRIV_REQUIRES
        button
        esp_adc
        esp_driver_gpio
        esp_driver_i2c
        esp_driver_ledc
        esp_driver_pcnt
        esp_pm
        esp_rom
        esp_timer
        nvs_flash
    WHOLE_ARCHIVE
)
