#!/usr/bin/env python3
"""Пассивное прослушивание RS-232 ReQuest IMA.

Скрипт ничего не передаёт в порт. Он лишь отображает полученные байты в HEX
и printable ASCII.
"""

import argparse
import time

import serial


def printable(data: bytes) -> str:
    return "".join(chr(byte) if 32 <= byte <= 126 else "." for byte in data)


def main() -> int:
    parser = argparse.ArgumentParser(description="Пассивное прослушивание COM-порта")
    parser.add_argument("--port", default="COM5", help="COM-порт (по умолчанию COM5)")
    parser.add_argument("--baud", type=int, default=1200, help="Скорость (по умолчанию 1200)")
    parser.add_argument("--seconds", type=float, default=60, help="Длительность, сек (по умолчанию 60)")
    args = parser.parse_args()

    # Не вызываем write(). DTR/RTS намеренно не переключаем: некоторые
    # USB-RS232 драйверы Windows сбоят при изменении этих линий до open().
    ser = serial.Serial(
        port=args.port,
        baudrate=args.baud,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=0.1,
        xonxoff=False,
        rtscts=False,
        dsrdtr=False,
    )

    print(f"Слушаю {args.port}: {args.baud} 8N1, {args.seconds:g} сек. Передача отключена.")
    print("Включите IMA или выполните действие на его передней панели. Ctrl+C — остановить.")

    try:
        end_time = time.monotonic() + args.seconds
        while time.monotonic() < end_time:
            waiting = ser.in_waiting
            data = ser.read(waiting or 1)
            if data:
                stamp = time.strftime("%H:%M:%S")
                print(f"{stamp}  RX ({len(data)}): {data.hex(' ')}   ASCII: {printable(data)}")
    except KeyboardInterrupt:
        print("Прослушивание остановлено.")
    except serial.SerialException as exc:
        print(f"Ошибка COM-порта: {exc}")
        print("Закройте все программы, которые могут использовать COM5, отключите и подключите адаптер, затем повторите запуск.")
        return 2
    finally:
        if ser.is_open:
            ser.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
