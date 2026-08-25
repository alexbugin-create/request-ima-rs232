#!/usr/bin/env python3
"""GET-опрос всех зон раннего ReQuest IMA в одном сеансе COM-порта.

Порт открывается один раз. После GET каждой зоны утилита собирает именно её
ответ, поэтому можно отделить штатный REQ88F от служебных сообщений прошивки.
Ничего в настройках усилителя не меняется.
"""

import argparse
import time

import serial


def build_get(zone: int) -> bytes:
    """REQ88C + 00 + zero-based zone + G + four spaces + FF."""
    return b"REQ88C" + bytes([0x00, zone - 1]) + b"G" + (b" " * 4) + b"\xFF"


def find_frames(data: bytes) -> list[bytes]:
    """Extract complete REQ88F frames from a possibly fragmented byte stream."""
    frames: list[bytes] = []
    start = 0
    while True:
        start = data.find(b"REQ88F", start)
        if start < 0:
            return frames
        end = data.find(b"\xFF", start + 6)
        if end < 0:
            return frames
        frames.append(data[start : end + 1])
        start = end + 1


def describe(frame: bytes) -> str:
    if len(frame) < 14:
        return "неполный кадр"
    # REQ88F + service byte 00 + zone + 82 + volume + state + source + balance + FF
    zone, volume, state, source, balance = frame[7], frame[9], frame[10], frame[11], frame[12]
    if not 0 <= zone <= 7:
        return f"необычный номер зоны {zone:02X}"
    status = {0: "normal", 2: "mute"}.get(state, f"0x{state:02X}")
    source_text = str(source + 1) if 0 <= source <= 7 else f"0x{source:02X}"
    return f"зона {zone + 1}: громкость {volume}, {status}, источник {source_text}, баланс {balance}"


def main() -> int:
    parser = argparse.ArgumentParser(description="ReQuest IMA: пакетный GET всех зон")
    parser.add_argument("--port", default="COM5", help="COM-порт (по умолчанию COM5)")
    parser.add_argument("--reply-timeout", type=float, default=1.5, help="Ожидание ответа на GET одной зоны, сек")
    parser.add_argument("--gap", type=float, default=0.15, help="Пауза после ответа перед следующим GET, сек")
    args = parser.parse_args()

    if args.reply_timeout <= 0 or args.gap < 0:
        parser.error("--reply-timeout должен быть больше 0, --gap не может быть отрицательным")

    with serial.Serial(
        args.port, 1200, serial.EIGHTBITS, serial.PARITY_NONE,
        serial.STOPBITS_ONE, timeout=0.05, xonxoff=False, rtscts=False, dsrdtr=False,
    ) as ser:
        ser.reset_input_buffer()
        print("COM открыт один раз. GET и приём отдельно для каждой зоны:")
        received_any = False
        for zone in range(1, 9):
            frame = build_get(zone)
            print(f"Зона {zone} — TX: {frame.hex(' ')}")
            ser.write(frame)
            ser.flush()
            received = bytearray()
            until = time.monotonic() + args.reply_timeout
            while time.monotonic() < until:
                chunk = ser.read(256)
                if chunk:
                    received.extend(chunk)

            if received:
                received_any = True
                raw = bytes(received)
                print(f"Зона {zone} — RX ({len(raw)} bytes): {raw.hex(' ')}")
                frames = find_frames(raw)
                if frames:
                    for status in frames:
                        print(f"  {describe(status)}")
                else:
                    print("  Служебный или неполный ответ: сохранён в сыром виде выше.")
            else:
                print(f"Зона {zone} — RX: нет данных")
            time.sleep(args.gap)

    return 0 if received_any else 2


if __name__ == "__main__":
    raise SystemExit(main())
