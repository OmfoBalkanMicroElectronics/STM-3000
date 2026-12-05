#include <Wire.h>
#include <hd44780.h>
#include <hd44780ioClass/hd44780_I2Cexp.h>
#include <USBComposite.h>

USBHID HID;
HIDKeyboard Keyboard(HID);
USBCompositeSerial CompositeSerial;

hd44780_I2Cexp lcd;

// 8 Seviyeli İnce Ses Dalgası (Waveform) Karakterleri
byte wave0[8] = {0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b01110};
byte wave1[8] = {0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b01110, 0b01110};
byte wave2[8] = {0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b01110, 0b01110, 0b01110};
byte wave3[8] = {0b00000, 0b00000, 0b00000, 0b00000, 0b01110, 0b01110, 0b01110, 0b01110};
byte wave4[8] = {0b00000, 0b00000, 0b00000, 0b01110, 0b01110, 0b01110, 0b01110, 0b01110};
byte wave5[8] = {0b00000, 0b00000, 0b01110, 0b01110, 0b01110, 0b01110, 0b01110, 0b01110};
byte wave6[8] = {0b00000, 0b01110, 0b01110, 0b01110, 0b01110, 0b01110, 0b01110, 0b01110};
byte wave7[8] = {0b01110, 0b01110, 0b01110, 0b01110, 0b01110, 0b01110, 0b01110, 0b01110};

// Pin Tanımları
const int potPins[3] = {PA0, PA1, PA2};
const int potCC[3]   = {10, 11, 12};
float smoothVal[3]   = {0, 0, 0};
int lastPotVal[3]    = {-1, -1, -1};

const int btnPins[2] = {PA3, PA4};
const int btnCC[2]   = {60, 61};
int lastBtnState[2]  = {HIGH, HIGH};
unsigned long lastDebounce[2] = {0, 0};

String currentTrack = "";
String idleBanner   = "| STM-3000 |  Muzik bekleniyor...   ";
String potNames[3]  = {"HI", "MID", "LOW"};

byte waveHistory[15] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
int vuLevel = 0;
int scrollIndex = 0;
unsigned long lastScrollTime = 0;
unsigned long lastWaveShift  = 0;

// Uyku Modu & Uyku Yazı Sistemi
unsigned long sleepTimeoutMs = 30000;
unsigned long lastActivityMs = 0;
unsigned long lastSleepAnimMs = 0;
bool isSleeping = false;
bool sleepBacklightOn = true;
String sleepLine1 = "   UYKU MODU (zzZ)  ";
String sleepLine2 = "  Dokununca uyanir  ";
int sleepRowOffset = 1;

bool needControlUpdate = true;
bool needTrackUpdate   = true;
bool needVuUpdate      = true;

// Yüksek dirençli potansiyometrelerde bile kanal karışmasını (crosstalk) önleyen izole ADC okuma
int readCleanADC(int pin) {
  // 1. Önce kullanılmayan PB0 pinini dijital ÇIKIŞ ve LOW (0V - GND) yapıp oku:
  // Bu işlem STM32 ADC kapasitöründeki önceki kanalın (PA1/PA2) voltajını 0V'a boşaltır!
  pinMode(PB0, OUTPUT);
  digitalWrite(PB0, LOW);
  analogRead(PB0);
  delayMicroseconds(300);

  // 2. Şimdi asıl pini (PA0, PA1 veya PA2) oku
  pinMode(pin, INPUT_ANALOG);
  analogRead(pin); // İlk geçiş okuması
  delayMicroseconds(500);

  long sum = 0;
  for (int k = 0; k < 16; k++) {
    sum += analogRead(pin);
    delayMicroseconds(50);
  }
  return sum / 16;
}


// Türkçe Q Klavye ile tam uyumlu tuş gönderici
void typeTurkishSafe(const char* text) {
  for (int i = 0; text[i] != '\0'; i++) {
    char c = text[i];
    if (c == ':') {
      Keyboard.write('?');
    } else if (c == '\\') {
      Keyboard.write('&');
    } else if (c == '-') {
      Keyboard.write('=');
    } else if (c == '.') {
      Keyboard.write('/');
    } else if (c == 'i') {
      Keyboard.write('\'');
    } else if (c == '1') {
      Keyboard.write('i');
    } else {
      Keyboard.write(c);
    }
    delay(20);
  }
}

void launchSerialMidiApp() {
  Keyboard.press(KEY_LEFT_GUI);
  Keyboard.press('r');
  delay(120);
  Keyboard.releaseAll();
  delay(500);

  typeTurkishSafe("C:\\Users\\monelge\\Desktop\\yaz1l1m\\serialmidi-master\\serialmidi.py");
  delay(100);
  Keyboard.write(KEY_RETURN);
}

void playSTM3000Intro() {
  lcd.backlight();
  lcd.clear();

  lcd.setCursor(0, 0);
  lcd.print("====================");

  const char* brand = "STM-3000";
  lcd.setCursor(6, 1);
  for (int i = 0; i < 8; i++) {
    lcd.print(brand[i]);
    delay(80);
  }

  lcd.setCursor(4, 2);
  lcd.print("DJ CONTROLLER");

  for (int step = 0; step < 26; step++) {
    lcd.setCursor(0, 3);
    for (int col = 0; col < 20; col++) {
      float s = sin((col + step) * 0.55);
      int h = map((int)(s * 100), -100, 100, 0, 7);
      lcd.write(constrain(h, 0, 7));
    }
    delay(55);
  }

  delay(300);
  lcd.clear();
}

void wakeUp() {
  lastActivityMs = millis();
  if (isSleeping) {
    isSleeping = false;
    lcd.backlight();
    lcd.clear();
    needTrackUpdate   = true;
    needVuUpdate      = true;
    needControlUpdate = true;
  }
}

void drawSleepScreen() {
  lcd.clear();
  char b1[21], b2[21];
  snprintf(b1, sizeof(b1), "%-20s", sleepLine1.c_str());
  snprintf(b2, sizeof(b2), "%-20s", sleepLine2.c_str());

  lcd.setCursor(0, sleepRowOffset);
  lcd.print(b1);
  lcd.setCursor(0, sleepRowOffset + 1);
  lcd.print(b2);
}

void enterSleep() {
  if (!isSleeping) {
    isSleeping = true;
    sleepRowOffset = 1;
    lastSleepAnimMs = millis();
    if (sleepBacklightOn) lcd.backlight();
    else lcd.noBacklight();
    drawSleepScreen();
  }
}

void setup() {
  USBComposite.setProductId(0x0030);
  HID.registerComponent();
  CompositeSerial.registerComponent();
  USBComposite.begin();

  Wire.begin();
  delay(300);

  lcd.begin(20, 4);
  lcd.backlight();

  lcd.createChar(0, wave0);
  lcd.createChar(1, wave1);
  lcd.createChar(2, wave2);
  lcd.createChar(3, wave3);
  lcd.createChar(4, wave4);
  lcd.createChar(5, wave5);
  lcd.createChar(6, wave6);
  lcd.createChar(7, wave7);

  // Pinleri açıkça analog giriş ve pull-up dijital giriş olarak ayarla
  for (int i = 0; i < 3; i++) {
    pinMode(potPins[i], INPUT_ANALOG);
  }
  for (int i = 0; i < 2; i++) {
    pinMode(btnPins[i], INPUT_PULLUP);
  }

  playSTM3000Intro();

  if (USBComposite) {
    Keyboard.begin();
    delay(200);
    launchSerialMidiApp();
  }

  for (int i = 0; i < 3; i++) {
    smoothVal[i] = readCleanADC(potPins[i]);
  }

  lastActivityMs = millis();
}

void pushWaveSample(int level) {
  for (int i = 0; i < 14; i++) {
    waveHistory[i] = waveHistory[i + 1];
  }
  waveHistory[14] = constrain(map(level, 0, 100, 0, 7), 0, 7);
  needVuUpdate = true;
}

String getActiveBannerText() {
  if (currentTrack.length() == 0) {
    return idleBanner;
  }
  return "> " + currentTrack + "  | STM-3000 |   ";
}

void drawTrackRow() {
  String banner = getActiveBannerText();
  String doubled = banner + banner;
  int idx = scrollIndex % banner.length();
  String window20 = doubled.substring(idx, idx + 20);

  lcd.setCursor(0, 0);
  lcd.print(window20);
}

void drawWaveRow() {
  lcd.setCursor(0, 1);
  lcd.print("SES: ");
  for (int i = 0; i < 15; i++) {
    lcd.write(waveHistory[i]);
  }
}

void drawControlsRows() {
  char line2[21], line3[21];
  int p1 = map(lastPotVal[0], 0, 127, 0, 100);
  int p2 = map(lastPotVal[1], 0, 127, 0, 100);
  int p3 = map(lastPotVal[2], 0, 127, 0, 100);

  snprintf(line2, sizeof(line2), "%-3.3s:%3d%%  %-3.3s:%3d%% ", potNames[0].c_str(), p1, potNames[1].c_str(), p2);
  snprintf(line3, sizeof(line3), "%-3.3s:%3d%%  B1:%c B2:%c ",
           potNames[2].c_str(), p3,
           (lastBtnState[0] == LOW ? '#' : '-'),
           (lastBtnState[1] == LOW ? '#' : '-'));

  lcd.setCursor(0, 2); lcd.print(line2);
  lcd.setCursor(0, 3); lcd.print(line3);
}

void sendMIDI(byte cmd, byte d1, byte d2) {
  CompositeSerial.write(cmd);
  CompositeSerial.write(d1);
  CompositeSerial.write(d2);
}

void checkSerialCommands() {
  while (CompositeSerial.available() > 0) {
    if (CompositeSerial.peek() == '#') {
      String cmd = CompositeSerial.readStringUntil('\n');
      cmd.trim();

      if (cmd.startsWith("#TRACK:")) {
        String newTrack = cmd.substring(7);
        if (newTrack != currentTrack) {
          currentTrack = newTrack;
          scrollIndex = 0;
          if (currentTrack.length() > 0) wakeUp();
          needTrackUpdate = true;
        }
      } else if (cmd.startsWith("#VU:")) {
        vuLevel = constrain(cmd.substring(4).toInt(), 0, 100);
        if (vuLevel > 2) wakeUp();
      } else if (cmd.startsWith("#NAMES:")) {
        String rest = cmd.substring(7);
        int c1 = rest.indexOf(',');
        int c2 = rest.indexOf(',', c1 + 1);
        if (c1 > 0 && c2 > c1) {
          potNames[0] = rest.substring(0, c1);
          potNames[1] = rest.substring(c1 + 1, c2);
          potNames[2] = rest.substring(c2 + 1);
          needControlUpdate = true;
        }
      } else if (cmd.startsWith("#SLEEP:")) {
        long sec = cmd.substring(7).toInt();
        sleepTimeoutMs = (sec > 0) ? (sec * 1000UL) : 0;
        wakeUp();
      } else if (cmd.startsWith("#SLPTXT1:")) {
        sleepLine1 = cmd.substring(9, 29);
        if (isSleeping) drawSleepScreen();
      } else if (cmd.startsWith("#SLPTXT2:")) {
        sleepLine2 = cmd.substring(9, 29);
        if (isSleeping) drawSleepScreen();
      } else if (cmd.startsWith("#SLPBL:")) {
        sleepBacklightOn = (cmd.substring(7).toInt() == 1);
        if (isSleeping) {
          if (sleepBacklightOn) lcd.backlight();
          else lcd.noBacklight();
        }
      } else if (cmd == "#SLEEPCMD") {
        enterSleep();
      } else if (cmd == "#WAKECMD") {
        wakeUp();
      } else if (cmd == "#PLAYINTRO") {
        wakeUp();
        playSTM3000Intro();
        needTrackUpdate = needVuUpdate = needControlUpdate = true;
      }
    } else {
      CompositeSerial.read();
    }
  }
}

void loop() {
  checkSerialCommands();

  // 1. Potansiyometreler (Tam izole ve filtreli)
  for (int i = 0; i < 3; i++) {
    int raw = readCleanADC(potPins[i]);
    smoothVal[i] = (0.35 * raw) + (0.65 * smoothVal[i]);
    int midiVal = map((int)smoothVal[i], 0, 4095, 0, 127);

    if (abs(midiVal - lastPotVal[i]) >= 2 || (midiVal == 0 && lastPotVal[i] != 0) || (midiVal == 127 && lastPotVal[i] != 127)) {
      sendMIDI(0xB0, potCC[i], midiVal);
      lastPotVal[i] = midiVal;
      wakeUp();
      needControlUpdate = true;
    }
  }

  // 2. Butonlar
  for (int i = 0; i < 2; i++) {
    int reading = digitalRead(btnPins[i]);
    if (reading != lastBtnState[i] && (millis() - lastDebounce[i]) > 50) {
      lastDebounce[i] = millis();
      lastBtnState[i] = reading;
      sendMIDI(0xB0, btnCC[i], (reading == LOW ? 127 : 0));
      wakeUp();
      needControlUpdate = true;
    }
  }

  if (vuLevel > 2 || currentTrack.length() > 0) {
    wakeUp();
  }

  if (!isSleeping && sleepTimeoutMs > 0 && (millis() - lastActivityMs > sleepTimeoutMs)) {
    enterSleep();
  }

  if (isSleeping) {
if (millis() - lastSleepAnimMs > 4000) {
lastSleepAnimMs = millis();
sleepRowOffset = (sleepRowOffset + 1) % 3;
drawSleepScreen();
}
delay(15);
return;
}
if (millis() - lastWaveShift > 75) {
lastWaveShift = millis();
pushWaveSample(vuLevel);
}
if (millis() - lastScrollTime > 320) {
lastScrollTime = millis();
String activeBanner = getActiveBannerText();
scrollIndex++;
if (scrollIndex >= (int)activeBanner.length()) {
scrollIndex = 0;
}
needTrackUpdate = true;
}
if (needTrackUpdate) {
drawTrackRow();
needTrackUpdate = false;
}
if (needVuUpdate) {
drawWaveRow();
needVuUpdate = false;
}
if (needControlUpdate) {
drawControlsRows();
needControlUpdate = false;
}
}