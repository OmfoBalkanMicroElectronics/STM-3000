# STM32-Traktor Kontrol Paneli

**STM32** tabanlı DJ kontrolcünüzü **Mixxx** ile çift yönlü **MIDI (CC)** ve **Seri Port (115200 baud)** üzerinden haberleştiren, canlı çalan şarkı bilgisini ve ses şiddeti (`VU`) geri beslemesini 20x4 LCD'ye aktarabilen masaüstü kontrol arayüzüdür.

## Özellikler

* **Sanal MIDI Arayüzü (`teVirtualMIDI`):** `STM32-Traktor` sanal MIDI portu üzerinden `CC 0xB0` mesajları gönderir ve Mixxx'ten gelen geri besleme (`CC 99`) verilerini okur.
* **Potansiyometre ve Buton Yönetimi:**
  * 3 potansiyometre (`POT 1 / PA0`, `POT 2 / PA1`, `POT 3 / PA2`) için görev seçimi, 3 karakterlik LCD etiketi, MIDI CC numarası (`1–98`), aktif/pasif durumu ve **Mixxx'e Tanıt** test butonu.
  * 2 buton (`BUTON 1 / PA3`, `BUTON 2 / PA4`) için görev seçimi, MIDI CC numarası (`1–98`), aktif/pasif durumu ve **Mixxx'e Tanıt** test butonu.
* **Canlı Şarkı ve VU Takibi:** Mixxx pencere başlığından çalan parçayı algılayıp `#TRACK:<şarkı>` olarak ve `CC 99` üzerinden gelen VU seviyesini `#VU:<0-100>` olarak STM32'ye gönderir.
* **LCD Uyku Modu ve Metin Ayarları:** Otomatik uyku süresi (`15 Saniye`, `30 Saniye`, `1 Dakika`, `5 Dakika`, `Kapalı`), uykuda arka ışık durumu, 1. ve 2. satır uyku mesajları ile anlık **Şimdi Uyut** (`#SLEEPCMD`) ve **Uyandır** (`#WAKECMD`) komutlarını yönetir.
* **Kalıcı Yapılandırma:** Tüm ayarlar `dj_ayarlar.json` dosyasına otomatik kaydedilir.

## Gereksinimler

* **İşletim Sistemi:** Windows
* **Python:** Python 3.x (`tkinter` dahili gelir)
* **Python Paketleri:** `pyserial`
* **Sürücü / Kütüphane:** `teVirtualMIDI` sürücüsü ve çalışma dizininde `teVirtualMIDI64.dll` (veya `teVirtualMIDI32.dll`)

### Kurulum

```bash
pip install pyserial
