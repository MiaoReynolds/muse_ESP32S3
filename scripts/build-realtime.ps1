$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
& docker run --rm --mount "type=bind,source=$projectRoot,target=/work" -w /work/muse-gadget-sdk/esp32 espressif/idf:v6.0.3 idf.py -B build-muse-175c-realtime -DIDF_TARGET=esp32s3 -DSDKCONFIG=build-muse-175c-realtime/sdkconfig '-DSDKCONFIG_DEFAULTS=sdkconfig.defaults;devices/sdkconfig.muse;devices/sdkconfig.muse-waveshare-s3-175c;/work/config/sdkconfig.realtime-voice' build
if ($LASTEXITCODE -ne 0) { throw 'Realtime firmware build failed.' }
