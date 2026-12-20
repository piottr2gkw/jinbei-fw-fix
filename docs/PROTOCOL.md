# Protokół radiowy Jinbei 2.4 GHz (`TR-Q7III` ↔ `HD-601` / `MSN III`)

Dokumentacja opracowana na podstawie deasemblacji firmware:
- `TR-Q6S.bin` (FM3, baza `0x00010000`)
- `TRQ7IIIS_V102_20260401.bin` (STM32/GD32, baza `0x08010000`)
- `HD-601-V.40-20200103.bin` (FM3, baza `0x00010000`)
- `MSNIII400/600/800_v41_20200102Jinbei.bin` (FM3, baza `0x00010000`)

---

## 1. Warstwa fizyczna (PHY)

Lampy i nadajniki wykorzystują układ radiowy 2.4 GHz klasy **nRF24L01+ / BK2423 / Si24R1** (komendy SPI: `W_TX_PAYLOAD_NOACK = 0xB0`, `R_RX_PAYLOAD = 0x61`, `RPD = 0x09`, `RF_CH = 0x25`).

| Parametr | Tryb `TTL-ALL` (`JINBEI`) | Starsze tryby (Canon/Nikon/Sony) |
| :--- | :--- | :--- |
| Prędkość transmisji (`RF_SETUP`) | `0x07` → **1 Mbps** (część ścieżek `0x0F` = 2 Mbps) | `0x27` → **250 kbps** |
| Moc nadajnika | `0 dBm` | `0 dBm` |
| Auto-ACK / Retransmisje | `EN_AA = 0x00`, `SETUP_RETR = 0x00` (**brak ACK, brak retransmisji sprzętowych**) | analogicznie |
| Szerokość adresu (`SETUP_AW`) | `0x01` → **3 bajty** | 3 bajty |
| CRC (`CONFIG = 0x0B`) | **1 bajt (8 bitów)** | 1 bajt |
| Kanały RF | **32 stałe kanały** (`2400–2482 MHz`, tablica `0x1FBB2` w `HD-601` / `0x26356` w `MSN III`), **brak FHSS** | stały kanał |

---

## 2. Dwa kanały logiczne (Pipe 0 i Pipe 1)

| Pipe | Rozmiar payloadu | Adres 3-bajtowy | Przeznaczenie | Czas ramki w eterze (`1 Mbps`) |
| :--- | :---: | :--- | :--- | :---: |
| **Pipe 0** | **1 B** | `[0x50, 0x80, 0xC0 + CH]` | Wyłącznie wyzwalanie błysku (broadcast: `0x01`, `0x0B`, `0x11–0x16`) | **`48 µs`** (`0.048 ms`) |
| **Pipe 1** | **16 B** | `[0x91, 0x80, 0xC0 + CH]` | Konfiguracja: pakiety globalne `0xB0` i grupowe `0xB1..0xBA` | **`~168 µs`** (`0.17 ms`) |

Ramka wyzwalania na Pipe 0 ma tylko **6 bajtów** w powietrzu (`1 B` preambuły + `3 B` adresu + `1 B` danych + `1 B` CRC = `48 bitów`).

---

## 3. Format pakietów konfiguracyjnych (Pipe 1, 16 B)

### 3.1. Pakiet globalny `0xB0` (`TR-Q7IIIS @ 0x8027D50`)
| Bajt | Znaczenie |
| :---: | :--- |
| `0` | `0xB0` (nagłówek ramki globalnej) |
| `1` | Flagi trybu (`bits 1:0` = tryb globalny, `0x03` = HSS/STROBO), `bit 7 (0x80)` = flaga synchronizacji stanu |
| `4` | W trybie STROBO: liczba błysków `N` (`1..100`) |
| `5` | W trybie STROBO: częstotliwość `Hz` (`1..100`) |
| `7` | `bit 7 (0x80)` = STROBO aktywne (`1` = ON, `0` = OFF) |

### 3.2. Pakiet grupowy `0xB1 + grupa` (`TR-Q7IIIS @ 0x8027E2E / 0x8028076`)
Wysyłany okresowo co **10 ms** (`0x8019F08`).

| Bajt | Znaczenie |
| :---: | :--- |
| `0` | `0xB1 + grupa` (ramka dla grupy A..P / `0xB1..0xC0`) |
| `1` | `bits 1:0`: tryb grupy (`3` = STROBO)<br>`bits 3:2 (0x0C)`: tryb lampy modelującej (`0x00` = OFF, `0x04`/`0x08` = PROP, `0x0C` = FREE %)<br>`bit 5 (0x20)`: stan lampy modelującej ON/OFF (`0x20` = ON, `0x00` = OFF) |
| `4` | **Moc błysku** (patrz sekcja 4: różnica 9-stop vs 10-stop!) |
| `6` | `bits 3:0`: kanał / ustawienia pomocnicze |
| `9` | **Moc w trybie STROBO** (indeks bezpośrednio) |
| `12` | **Precyzyjna moc lampy modelującej (`1..100%`)** gdy `pkt[1] & 0x0C == 0x0C` |

---

## 4. Kodowanie mocy: `9 STOP` vs `10 STOP`

Zweryfikowane bezpośrednio w `TRQ7IIIS.asm` (`0x8020FC8`, `0x8023878`, `0x8027FB0`, `0x80281CC`):

| Tryb na nadajniku `TR-Q7III` | Zakres `pkt[4]` w eterze | Różnica |
| :--- | :---: | :--- |
| **9-stopniowy** (`0x8020FC8 == 0`) | **`10..90`** (`1.0..9.0`) | Lampa musi odjąć `10` → `idx = 0..80` |
| **10-stopniowy** (`0x8020FC8 == 1`) | **`0..90`** (`1.0..10.0`) | Nadajnik **już odejmuje `10`** przed wysłaniem → `idx = 0..90` |

> **Dlaczego oryginalne lampy i wczesna łatka zawsze zatrzymywały się na `9.0`?**
> Oryginalny kod w lampach (`HD-601 @ 0x1C96A`, `MSN III @ 0x1A184`) bezwarunkowo odrzucał `pkt[4] < 10`, odejmował `10` i obcinał wynik do `80` (`9.0`). W nowym firmware (`patch_fw_v2.py`) dekodowanie zależy od wybranego trybu `9 STOP` / `10 STOP` / `10 EXT`.

---

## 5. Dlaczego lampa modelująca nie działała z `TR-Q7III`

W oryginalnym parserze `TTL-ALL` (`HD-601 @ 0x1C862..0x1C8C4`, `MSN III @ 0x19FB4..0x1A014`) występowały dwie blokady na bicie `pkt[1] & 0x20`:

1. **Bramka na ramce `0xB0`:** Parser `0xB1..0xBA` całkowicie ignorował sterowanie lampą modelującą, dopóki wcześniej nie przyszła ramka `0xB0` z bitem `0x80`. Tymczasem `TR-Q7III` przy części akcji z ekranu dotykowego (`0x8026090`) wysyła **wyłącznie `0xB1..0xC0`** (bez `0xB0`).
2. **Asymetryczna blokada `ON`:** Komenda **OFF** wykonywała się zawsze, natomiast komenda **ON** miała dodatkowy warunek `cbnz r0, skip` na fladze trybu lampy — po cichu odrzucała włączenie (np. przy aktywnym HSS lub gdy grupa była wcześniej wyłączona).

---

## 6. Szybkość, powtarzalność i stabilność wyzwalania

- **Odbiór przez przerwanie sprzętowe `EXTI` (`IRQ 5`)** — natychmiastowe wywołanie `fire_flash` bez czekania na pętlę główną.
- **Całkowita latencja** od początku ramki do otwarcia IGBT: **`~100–200 µs` (`0.1–0.2 ms`)**.
- **Prawdziwy broadcast:** wszystkie lampy na kanale dostają tę samą 1-bajtową ramkę jednocześnie (brak sekwencyjnego wyzwalania grup).
- **Okno martwe po błysku:** `20 ms` (`delay_ms(20)`), aby ignorować powtórki pakietu w tym samym burście.

### Zidentyfikowane źródła rozjazdu czasowego między lampami
1. **Brak FHSS + 1-bajtowe CRC + brak ACK:** przy silnych zakłóceniach 2.4 GHz (Wi-Fi/BT) jedna lampa może złapać 1. kopię ramki z burstu, a druga dopiero 2. lub 3. (rozjazd od kilkuset µs do kilku ms lub brak błysku). Pomaga wybór czystego kanału z górnej części pasma (`2474–2482 MHz`, np. przez wbudowany **`CH SCAN`** lub **`Auto CH Refresh`** w `TR-Q7III`).
2. **Rysowanie LCD wewnątrz `EXTI` w `MSN III`:** w przeciwieństwie do `HD-601` (gdzie `EXTI` tylko ustawia flagi odświeżania), oryginalny `MSN III` rysuje ikony LCD po SPI bezpośrednio w przerwaniu RF. Jednoczesna zmiana parametru i wyzwolenie migawki mogą opóźnić `MSN III` o kilka ms.
3. **Wspólny wektor `IRQ 5`:** w `HD-601` radio dzieli przerwanie z enkoderem/przyciskami bez podniesionego priorytetu NVIC.
4. **Różna fizyka błysku w trybie `Normal`:** inne okresy kluczowania IGBT (`52.5/70 µs` vs `58.2/105 µs`) i różna energia palników (400/600/800 Ws) wpływają na kształt impulsu świetlnego.
