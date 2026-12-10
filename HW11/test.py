from time import sleep_ms
import LCD
import bluetooth
from ble_simple_peripheral import BLESimplePeripheral
import random

LCD.Init()
Black = LCD.RGB(0, 0, 0)
White = LCD.RGB(250, 250, 250)

bank = 100
phase_on = False
point = 0
last_roll = (0, 0)
pass_bet = 0
place = {6: 0, 8: 0}
msg = ""
queue = []

ble = bluetooth.BLE()
sp = BLESimplePeripheral(ble)

def on_rx(data):
    queue.append(data)

sp.on_write(on_rx)

def reset_game():
    global phase_on, point, pass_bet
    phase_on = False
    point = 0
    pass_bet = 0
    place[6] = 0
    place[8] = 0

def do_pass(parts):
    global bank, pass_bet
    if phase_on:
        return "PASS only when OFF"
    if pass_bet > 0:
        return "Bet already placed"
    try:
        amt = int(parts[1])
    except (ValueError, IndexError):
        return "Use PASS,amt"
    if amt <= 0 or amt > bank:
        return "Invalid amount"
    bank -= amt
    pass_bet = amt
    return "Pass bet $%d" % amt

def do_place(parts):
    global bank
    if not phase_on:
        return "PLACE only when ON"
    try:
        num = int(parts[1])
        amt = int(parts[2])
    except (ValueError, IndexError):
        return "Use PLACE,6,amt"
    if num not in place or amt <= 0 or amt > bank:
        return "Invalid bet"
    bank -= amt
    place[num] += amt
    return "Place %d $%d" % (num, place[num])

def do_roll():
    global bank, phase_on, point, last_roll
    d1 = random.randint(1, 6)
    d2 = random.randint(1, 6)
    last_roll = (d1, d2)
    r = d1 + d2
    if not phase_on:
        if pass_bet == 0:
            return "Place PASS first"
        if r in (7, 11):
            bank += 2 * pass_bet
            reset_game()
            return "%d: WIN" % r
        if r in (2, 3, 12):
            reset_game()
            return "%d: CRAPS" % r
        phase_on = True
        point = r
        return "%d: point set" % r
    if r == 7:
        reset_game()
        return "7: LOSE"
    if r in place and place[r] > 0:
        bank += (12 * place[r]) // 10
    if r == point:
        bank += (12 * pass_bet) // 10
        reset_game()
        return "%d: POINT WIN" % r
    return "%d: roll again" % r

def New_Screen():
    LCD.Clear(Black)
    LCD.Box(0, 0, 479, 319, White)
    LCD.Title('Craps', White, Black)
    LCD.Text("Bank:", 20, 60, White, Black)
    LCD.Text("Phase:", 20, 100, White, Black)
    LCD.Text("Point:", 20, 140, White, Black)
    LCD.Text("Roll:", 20, 180, White, Black)
    LCD.Text("Bets", 20, 230, White, Black)

def draw():
    LCD.Text("$%-8d" % bank, 120, 60, White, Black)
    LCD.Text("%-4s" % ("ON" if phase_on else "OFF"), 120, 100, White, Black)
    LCD.Text("%-4s" % (point if point else "--"), 120, 140, White, Black)
    LCD.Text("%-10s" % ("%d + %d" % last_roll), 120, 180, White, Black)
    LCD.Text("Pass $%-4d 6 $%-4d 8 $%-4d" % (pass_bet, place[6], place[8]), 20, 260, White, Black)
    LCD.Text("%-24s" % msg, 20, 290, White, Black)

def send_status():
    if not sp.is_connected():
        return
    lines = [
        "Bank:$%d" % bank,
        "Phase:%s Pt:%s" % ("ON" if phase_on else "OFF", point if point else "--"),
        "Roll:%d+%d" % last_roll,
        "P:$%d 6:$%d 8:$%d" % (pass_bet, place[6], place[8]),
        msg,
    ]
    for l in lines:
        sp.send(l[:19] + "\n")
        sleep_ms(30)

New_Screen()
dirty = True
was_connected = False

while True:
    connected = sp.is_connected()
    if connected and not was_connected:
        dirty = True
    was_connected = connected

    while queue:
        data = queue.pop(0)
        try:
            parts = [p.strip() for p in data.decode().strip().upper().split(',')]
        except UnicodeError:
            continue
        if parts[0] == 'PASS':
            msg = do_pass(parts)
        elif parts[0] == 'PLACE':
            msg = do_place(parts)
        elif parts[0] == 'ROLL':
            msg = do_roll()
        else:
            msg = "Bad command"
        if bank == 0 and pass_bet == 0 and not phase_on:
            bank = 100
            msg = "Broke - bank reset"
        dirty = True

    if dirty:
        draw()
        send_status()
        dirty = False

    sleep_ms(50)