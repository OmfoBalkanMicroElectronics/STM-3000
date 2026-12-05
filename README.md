# 🎛️ STM32-Traktor Kontrol Paneli

**STM32-Traktor Kontrol Paneli**, STM32 mikrodenetleyicisi tabanlı özel DJ kontrolcünüzü **Mixxx** DJ yazılımı ile çift yönlü **MIDI (`CC`)** ve **Seri Port (`115200` baud)** üzerinden haberleştiren masaüstü kontrol arayüzüdür. 

Fiziksel potansiyometre ve buton verilerini sanal MIDI sinyallerine dönüştürürken; Mixxx üzerinde o an çalan şarkı bilgisini, ses şiddeti (`VU`) geri beslemesini ve LCD uyku/ekran ayarlarını gerçek zamanlı olarak STM32 üzerindeki 20x4 karaktere sahip LCD ekrana aktarır.

---

## ✨ Öne Çıkan Özellikler

* **Çift Yönlü Sanal MIDI (`teVirtualMIDI`):** `STM32-Traktor` adıyla sanal bir MIDI portu oluşturur. Donanımdan gelen verileri `0xB0` (`Control Change`) mesajları olarak Mixxx'e gönderir ve Mixxx'ten gelen ses seviyesi geri bildirimlerini (`CC 99`) dinler.
* **Özelleştirilebilir Donanım Haritası:**
  * **3 Adet Potansiyometre (`PA0`, `PA1`, `PA2`):** Her bir pot için görev atama, 20x4 LCD'de görünecek 3 karakterlik kısa isim belirleme, hedef MIDI `CC` numarası (`1–98`), aktif/pasif durumu ve **Mixxx'e Tanıt** test butonu.
  * **2 Adet Buton (`PA3`, `PA4`):** Her bir buton için görev atama, hedef MIDI `CC` numarası (`1–98`), aktif/pasif durumu ve anlık bas-bırak sinyali üreten **Mixxx'e Tanıt** test butonu.
* **Canlı Şarkı Adı ve VU Meter Senkronizasyonu:**
  * Windows API (`EnumWindows`) aracılığıyla açık olan Mixxx penceresinin başlığından çalan şarkıyı otomatik yakalar, Türkçe karakterleri LCD uyumlu ASCII formatına dönüştürür (`ç→c`, `ş→s` vb.) ve STM32'ye iletir.
  * Mixxx'ten `CC 99` üzerinden gelen ses şiddetini `%0–%100` aralığına ölçekleyerek hem arayüzdeki barda hem de donanım ekranında canlı gösterir.
* **Akıllı LCD Uyku Modu Yönetimi:** Otomatik uyku süresi (`15 Saniye`, `30 Saniye`, `1 Dakika`, `5 Dakika`, `Kapalı`), uyku modunda arka ışık kontrolü, özelleştirilebilir 2 satırlık uyku ekranı metni ve anlık **Şimdi Uyut** / **Uyandır** komutları.
* **Kalıcı Ayarlar:** Yapılan tüm port, CC, etiket ve uyku ayarları otomatik olarak `dj_ayarlar.json` dosyasına kaydedilir.

---

## 🏗️ Sistem Mimarisi

```text
[ STM32 Donanım ] ──(UART 115200: 0xB0, CC, VAL)──► [ Python Kontrol Paneli ] ──(teVirtualMIDI)──► [ Mixxx ]
[   (20x4 LCD)    ] ◄─(UART 115200: #TRACK, #VU)─── [   (Tkinter Arayüzü)   ] ◄──(MIDI CC 99)──── [  Yazılımı ]
```

---

## 🛠️ Gereksinimler ve Kurulum

### 1. Yazılım ve Sürücü Gereksinimleri
* **İşletim Sistemi:** Windows 10 / 11
* **Python:** Python 3.8 veya üzeri (`tkinter` dahili olarak gelir)
* **teVirtualMIDI Sürücüsü:** Tobias Erichsen tarafından geliştirilen `teVirtualMIDI` sürücüsünün sisteminizde kurulu olması gerekir.

### 2. Kurulum Adımları

1. Depoyu bilgisayarınıza klonlayın veya dosyaları indirin:
   ```bash
   git clone https://github.com/kullaniciadi/stm32-traktor-panel.git
   cd stm32-traktor-panel
   ```

2. Gerekli Python seri haberleşme kütüphanesini yükleyin:
   ```bash
   pip install pyserial
   ```

3. Kullandığınız Python mimarisine uygun **`teVirtualMIDI64.dll`** (64-bit Python için) veya **`teVirtualMIDI32.dll`** (32-bit Python için) dosyasını projenin ana dizinine (`.py` dosyasıyla aynı klasöre) yerleştirin.

---

## 🚀 Kullanım Kılavuzu

1. **Uygulamayı Başlatın:**
   ```bash
   python main.py
   ```
   *(Alt durum çubuğunda `Hazır | Sanal MIDI Portu Açık: STM32-Traktor` mesajını görmelisiniz.)*

2. **STM32 Bağlantısını Kurun:**
   * Üst paneldeki **STM32 PORT** açılır listesinden cihazınızın bağlı olduğu COM portunu seçin (gerekirse `↻` butonu ile listeyi yenileyin).
   * **BAĞLAN & AKTAR** butonuna tıklayın.

3. **Mixxx Eşleştirmesi Yapın:**
   * Mixxx uygulamasını açın ve **Tercihler (Preferences) → Kontroller (Controllers)** menüsüne gidin.
   * Listeden **`STM32-Traktor`** cihazını seçin ve etkinleştirin.
   * Mixxx'in *MIDI Learning* (MIDI Öğrenme) sihirbazını açarak arayüzdeki **Mixxx'e Tanıt** butonlarıyla pot ve butonlarınızı kolayca eşleyin.

4. **LCD ve Uyku Ayarlarını Özelleştirin:**
   * Alt panelden otomatik uyku süresini, uyku ekranında görünecek 1. ve 2. satır metinlerini belirleyin ve **Kaydet & Gönder** butonuna tıklayarak ayarları STM32 belleğine aktarın.

---

## 📡 Seri Haberleşme Protokolü

Uygulama ve STM32 arasında **115200 baud** hızında çift yönlü iletişim kurulur:

### STM32 → PC (Donanım Girişleri)
STM32, potansiyometre veya buton durumu değiştiğinde 3 baytlık standart MIDI CC paketi gönderir:
* **Potansiyometreler:** `0xB0`, `10` / `11` / `12` (`POT 1–3`), `0–127` (Değer)
* **Butonlar:** `0xB0`, `60` / `61` (`BUTON 1–2`), `127` (Basıldı) / `0` (Bırakıldı)

### PC → STM32 (LCD ve Sistem Komutları)
PC tarafı, satır sonu (`\n`) ile biten ASCII metin komutları gönderir:

| Komut | Örnek | Açıklama |
| :--- | :--- | :--- |
| `#NAMES:P1,P2,P3` | `#NAMES:HI,MID,LOW` | 3 potansiyometre için LCD'de görünecek 3 karakterlik etiketleri belirler. |
| `#TRACK:<şarkı>` | `#TRACK:Daft Punk - One More Time` | Mixxx'te çalan parçanın adını LCD'ye gönderir. |
| `#VU:<0-100>` | `#VU:78` | Anlık ses şiddeti seviyesini yüzde olarak iletir. |
| `#SLEEP:<saniye>` | `#SLEEP:30` | Otomatik uyku süresini saniye cinsinden ayarlar (`0` = Uyku modu kapalı). |
| `#SLPTXT1:<metin>` | `#SLPTXT1:   UYKU MODU (zzZ)  ` | Uyku modunda LCD 1. satırda görünecek metni ayarlar (maks. 20 karakter). |
| `#SLPTXT2:<metin>` | `#SLPTXT2:  Dokununca uyanir  ` | Uyku modunda LCD 2. satırda görünecek metni ayarlar (maks. 20 karakter). |
| `#SLPBL:<0\|1>` | `#SLPBL:1` | Uyku modundayken LCD arka ışığının açık (`1`) veya kapalı (`0`) kalmasını sağlar. |
| `#SLEEPCMD` | `#SLEEPCMD` | LCD'yi bekleme süresini doldurmadan anında uyku moduna geçirir. |
| `#WAKECMD` | `#WAKECMD` | Uyku modundaki LCD'yi anında uyandırır. |
