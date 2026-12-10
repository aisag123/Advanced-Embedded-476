from time import sleep_ms
import LCD
import network
import socket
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
msg = "Place a PASS bet"

# ---------------- WiFi access point ----------------
ssid = 'Pico-Craps'
password = 'craps1234'   # must be at least 8 characters

ap = network.WLAN(network.AP_IF)
ap.config(essid=ssid, password=password)
ap.active(True)

while ap.active() == False:
    pass
ip = ap.ifconfig()[0]
print('AP Mode Is Active, You can Now Connect')
print('IP Address To Connect to:: ' + ip)

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(('', 80))
s.listen(5)

# ---------------- game logic ----------------
def reset_game():
    global phase_on, point, pass_bet
    phase_on = False
    point = 0
    pass_bet = 0
    place[6] = 0
    place[8] = 0

def do_pass(amt):
    global bank, pass_bet
    if phase_on:
        return "PASS only when OFF"
    if pass_bet > 0:
        return "Bet already placed"
    try:
        amt = int(amt)
    except ValueError:
        return "Enter a whole number"
    if amt <= 0 or amt > bank:
        return "Invalid amount"
    bank -= amt
    pass_bet = amt
    return "Pass bet $%d" % amt

def do_place(num, amt):
    global bank
    if not phase_on:
        return "PLACE only when ON"
    try:
        num = int(num)
        amt = int(amt)
    except ValueError:
        return "Enter a whole number"
    if num not in place or amt <= 0 or amt > bank:
        return "Invalid bet"
    bank -= amt
    place[num] += amt
    return "Place %d $%d" % (num, place[num])

def do_roll():
    global bank, phase_on, point, last_roll
    if not phase_on and pass_bet == 0:
        return "Place PASS first"
    d1 = random.randint(1, 6)
    d2 = random.randint(1, 6)
    last_roll = (d1, d2)
    r = d1 + d2
    if not phase_on:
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

# ---------------- LCD ----------------
def New_Screen():
    LCD.Clear(Black)
    LCD.Box(0, 0, 479, 319, White)
    LCD.Title('Craps WiFi', White, Black)
    LCD.Text("Bank:", 20, 60, White, Black)
    LCD.Text("Phase:", 20, 100, White, Black)
    LCD.Text("Point:", 20, 140, White, Black)
    LCD.Text("Roll:", 20, 180, White, Black)
    LCD.Text("IP:", 260, 60, White, Black)
    LCD.Text(ip, 300, 60, White, Black)
    LCD.Text("Bets", 20, 230, White, Black)

def draw():
    LCD.Text("$%-8d" % bank, 120, 60, White, Black)
    LCD.Text("%-4s" % ("ON" if phase_on else "OFF"), 120, 100, White, Black)
    LCD.Text("%-4s" % (point if point else "--"), 120, 140, White, Black)
    LCD.Text("%-10s" % ("%d + %d" % last_roll), 120, 180, White, Black)
    LCD.Text("Pass $%-4d 6 $%-4d 8 $%-4d" % (pass_bet, place[6], place[8]), 20, 260, White, Black)
    LCD.Text("%-24s" % msg, 20, 290, White, Black)

# ---------------- web page ----------------
def web_page():
    f = open("craps.html", "rt")
    x = f.read()
    f.close()
    return x.format(bank=bank,
                    phase="ON" if phase_on else "OFF",
                    point=point if point else "--",
                    roll="%d + %d" % last_roll,
                    pass_bet=pass_bet, p6=place[6], p8=place[8],
                    msg=msg)

def parse_query(request):
    try:
        path = request.decode().split('\r\n')[0].split(' ')[1]
    except (UnicodeError, IndexError):
        return {}
    args = {}
    if '?' in path:
        for pair in path.split('?', 1)[1].split('&'):
            if '=' in pair:
                k, v = pair.split('=', 1)
                args[k] = v.upper()
    return args

def handle(args):
    global bank, msg
    cmd = args.get('cmd', '')
    if cmd == 'PASS':
        msg = do_pass(args.get('amt', ''))
    elif cmd == 'PLACE':
        msg = do_place(args.get('num', ''), args.get('amt', ''))
    elif cmd == 'ROLL':
        msg = do_roll()
    else:
        msg = "Bad command"
    if bank == 0 and pass_bet == 0 and not phase_on:
        bank = 100
        msg = "Broke - bank reset"

# ---------------- main loop ----------------
New_Screen()
draw()

while True:
    conn, addr = s.accept()
    try:
        request = conn.recv(1024)
        print('Got a connection from %s' % str(addr))
        if b'favicon' in request:
            conn.send('HTTP/1.1 404 Not Found\r\nConnection: close\r\n\r\n')
        else:
            args = parse_query(request)
            if 'cmd' in args:
                handle(args)
                draw()
                conn.send('HTTP/1.1 303 See Other\r\nLocation: /\r\nConnection: close\r\n\r\n')
            else:
                conn.send('HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n')
                conn.sendall(web_page())
    except OSError as e:
        print('Connection error:', e)
    conn.close()
    sleep_ms(10)
