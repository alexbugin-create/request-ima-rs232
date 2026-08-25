#!/usr/bin/env python3
"""Прямое управление ранним ReQuest IMA через USB-RS232.

Команды подтверждены перехватом оригинального ReQuest AMX-модуля.
Порт по умолчанию: COM5, 1200 8N1.
"""

import argparse
import time

import serial


def check_zone(zone: int) -> None:
    if not 1 <= zone <= 8:
        raise ValueError("Зона должна быть от 1 до 8")


def packet(zone: int, command: int, values: bytes = b"") -> bytes:
    """REQ88C, service byte 00, zero-based zone, command, payload[4], FF."""
    check_zone(zone)
    if len(values) > 4:
        raise ValueError("Payload длиннее четырёх байт")
    # Перехват оригинального AMX: первый байт адреса всегда 00;
    # второй — номер зоны 00...07. Для зоны 1 оба нулевые, что прежде
    # маскировало перестановку этих полей в раннем USB-скрипте.
    return b"REQ88C" + bytes([0x00, zone - 1, command]) + values.ljust(4, b" ") + b"\xFF"


def build_command(args: argparse.Namespace) -> bytes:
    action = args.action
    if action == "status":
        return packet(args.zone, 0x47)
    if action == "source":
        if not 1 <= args.value <= 8:
            raise ValueError("Источник должен быть от 1 до 8")
        return packet(args.zone, 0x33, bytes([args.value - 1, 0x00]))
    if action == "volume":
        if not 0 <= args.value <= 255:
            raise ValueError("Уровень громкости должен быть от 0 до 255")
        # Абсолютная громкость: 37 <level>. Подтверждено пакетом
        # инициализации исходного AMX-модуля (37 1C для уровня 28).
        return packet(args.zone, 0x37, bytes([args.value]))
    if action == "volume-up":
        return packet(args.zone, 0x35, bytes([args.step]))
    if action == "volume-down":
        return packet(args.zone, 0x36, bytes([args.step]))
    if action == "mute":
        return packet(args.zone, 0x38)
    if action == "unmute":
        return packet(args.zone, 0x39)
    if action == "bass":
        return packet(args.zone, 0x3E, bytes([args.value]))
    if action == "treble":
        # 41 подтверждён при инициализации оригинальным модулем.
        return packet(args.zone, 0x41, bytes([args.value]))
    if action == "eq":
        return packet(args.zone, 0x42, bytes(args.values))
    if action == "balance":
        return packet(args.zone, 0x4A, bytes([args.value]))
    raise ValueError("Неизвестная команда")


def main() -> int:
    parser = argparse.ArgumentParser(description="ReQuest IMA: прямое USB-RS232 управление")
    parser.add_argument("--port", default="COM5", help="COM-порт (по умолчанию COM5)")
    parser.add_argument("--zone", type=int, default=1, help="Зона 1...8")
    parser.add_argument("--timeout", type=float, default=2.0, help="Ожидание ответа, сек")
    parser.add_argument("--step", type=int, default=3, help="Шаг громкости для volume-up/down")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status")
    p = sub.add_parser("source"); p.add_argument("value", type=int, help="Источник 1...8")
    p = sub.add_parser("volume"); p.add_argument("value", type=int, help="Абсолютный уровень (исходный: 28)")
    sub.add_parser("volume-up")
    sub.add_parser("volume-down")
    sub.add_parser("mute")
    sub.add_parser("unmute")
    p = sub.add_parser("bass"); p.add_argument("value", type=int, help="Уровень, например 6")
    p = sub.add_parser("treble"); p.add_argument("value", type=int, help="Уровень, например 6")
    p = sub.add_parser("eq"); p.add_argument("values", type=int, nargs=3, help="Три уровня EQ")
    p = sub.add_parser("balance"); p.add_argument("value", type=int, help="Баланс: 15 центр")
    args = parser.parse_args()

    frame = build_command(args)
    print(f"TX ({len(frame)}): {frame.hex(' ')}")
    with serial.Serial(args.port, 1200, serial.EIGHTBITS, serial.PARITY_NONE,
                       serial.STOPBITS_ONE, timeout=0.1, xonxoff=False,
                       rtscts=False, dsrdtr=False) as ser:
        ser.reset_input_buffer()
        ser.write(frame)
        ser.flush()
        # IMA подтверждает состояние ответом на GET, поэтому повторяем
        # штатную последовательность оригинального AMX-модуля: SET, затем GET.
        if args.action != "status":
            time.sleep(0.10)
            verify = packet(args.zone, 0x47)
            print(f"TX GET ({len(verify)}): {verify.hex(' ')}")
            ser.write(verify)
            ser.flush()
        reply = bytearray()
        until = time.monotonic() + args.timeout
        while time.monotonic() < until:
            data = ser.read(1)
            if data:
                reply.extend(data)
                if data == b"\xFF":
                    break
    print("RX: " + (bytes(reply).hex(" ") if reply else "нет данных"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
