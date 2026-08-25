#!/usr/bin/env python3
"""Безопасный GET-тест для раннего ReQuest IMA по RS-232.

Отправляет только подтвержденный оригинальным AMX-модулем запрос состояния
одной зоны; настройки усилителя не изменяются.
"""

import argparse
import time

import serial


def build_get(zone: int) -> bytes:
    if not 1 <= zone <= 8:
        raise ValueError("Зона должна быть от 1 до 8")

    # Подтверждено перехватом оригинального AMX-модуля:
    # REQ88C + 00 + zone (0...7) + 'G' + четыре пробела + FF = 14 байт.
    return b"REQ88C" + bytes([0x00, zone - 1]) + b"G" + (b" " * 4) + b"\xFF"


def main() -> int:
    parser = argparse.ArgumentParser(description="ReQuest IMA: безопасный GET статуса")
    parser.add_argument("--port", default="COM5", help="COM-порт (по умолчанию COM5)")
    parser.add_argument("--zone", type=int, default=1, help="Зона 1...8 (по умолчанию 1)")
    parser.add_argument("--all", action="store_true", help="Опросить последовательно все 8 зон")
    parser.add_argument("--timeout", type=float, default=2.0, help="Таймаут ответа, сек")
    args = parser.parse_args()

    with serial.Serial(
        port=args.port,
        baudrate=1200,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=0.1,
        xonxoff=False,
        rtscts=False,
        dsrdtr=False,
    ) as ser:
        ser.reset_input_buffer()
        zones = range(1, 9) if args.all else [args.zone]
        received_any = False

        for zone in zones:
            packet = build_get(zone)
            print(f"Зона {zone} — TX ({len(packet)} bytes): {packet.hex(' ')}")
            ser.reset_input_buffer()
            ser.write(packet)
            ser.flush()

            response = bytearray()
            deadline = time.monotonic() + args.timeout
            while time.monotonic() < deadline:
                byte = ser.read(1)
                if byte:
                    response.extend(byte)
                    if byte == b"\xFF":
                        break

            if response:
                received_any = True
                print(f"Зона {zone} — RX ({len(response)} bytes): {bytes(response).hex(' ')}")
            else:
                print(f"Зона {zone} — RX: нет данных")

            time.sleep(0.15)

    return 0 if received_any else 2


if __name__ == "__main__":
    raise SystemExit(main())
