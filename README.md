# Jinbei Studio Flash Custom Firmware (`HD-601` & `MSN III 400/600/800`)

Inżynieria wsteczna, analiza protokołu radiowego **2.4 GHz** oraz zestaw modyfikacji firmware dla lamp studyjnych **Jinbei HD-601** oraz **MSN III (400 / 600 / 800)** współpracujących z nadajnikiem **TR-Q7III**.

Wszystkie modyfikacje mieszczą się w istniejących wolnych obszarach pamięci (*dead-code caves*) po wyłączonych starych protokołach bezprzewodowych — **bez zmiany rozmiaru plików `.bin`** i bez naruszania nagłówka bootloadera (`0x11223344`).

---

## Najważniejsze funkcje i poprawki

| Obszar | Opis |
| :--- | :--- |
| **Lampa modelująca z `TR-Q7III`** | Usunięto obie blokady w parserze `TTL-ALL` (wymóg wcześniejszej ramki `0xB0` oraz asymetryczną blokadę komendy `ON`). Obsługa wyzwala się na zmianę stanu (*edge-triggered*), dzięki czemu nie blokuje lokalnego panelu lampy. |
| **Precyzyjne sterowanie mocą modelującej (`1%–100%`)** | Odczyt precyzyjnej wartości procentowej z `rx_buf[12]`, dokładne wyświetlanie na ekranie LCD (`1%..99%`, `100`), poprawiona obsługa trybu `PROP`. |
| **Podmenu zakresu PWM modelującej** | Przełącznik **`PWM 0%`** (rzeczywiste wypełnienie `1%–100%`) vs **`PWM ORG`** (skalowane od fabrycznego progu minimalnego do `100%`). |
| **Tryb `STROBO` (Multi-flash)** | Obsługa pakietu globalnego `0xB0` (`N`, `Hz`) oraz mocy z pakietu grupowego (`rx_buf[9]`), pętla wielobłyskowa i żółta plakietka **`STROBO`** wyświetlana w linii `t0.5` zarówno w trybie Freeze, jak i poza nim. |
| **Regulacja mocy `9 STOP` / `10 STOP` / `10 EXT`** | 3-stanowy przycisk w menu:<br>• **`9 STOP`** — fabryczne `1.0–9.0` (`idx 0..80`)<br>• **`10 STOP`** — `1.0–10.0` (duże `10` na ekranie; `2.0–10.0` → oryginalne `0..80`, `1.0–1.9` → minimum `idx 0`)<br>• **`10 EXT`** — `1.0–10.0` z przeliczonymi tablicami IGBT i `t0.5` dla dodatkowego stopnia `1.0–1.9`. |
| **Skaner kanałów 2.4 GHz (`CH SCAN`)** | Przycisk w menu skanujący wszystkie **32 kanały** przy użyciu rejestru `RPD` (`0x09`) modułu radiowego i automatycznie ustawiający najczystszy kanał. |
| **Uproszczone tryby bezprzewodowe** | Z menu usunięto przestarzałe tryby TTL marek aparatów — zostały tylko **`OFF`** oraz **`JINBEI`** (`TTL-ALL`). |
| **Poprawka wyświetlania `t0.5` + easter egg** | Procedura `t0.5` rysuje wartość bezpośrednio z uwzględnieniem wybranego trybu `9/10/10 EXT` (oraz odświeża się natychmiast po przełączeniu trybu). Przy mocy **`5.4`** wyświetla **`1/piotrek`**. |
| **Podbite wersje firmware** | `HD-601`: `V4.0` → **`V4.2`**, `MSN III`: `V4.1` → **`V4.3`**. |

### Ostatnie poprawki zweryfikowane w emulatorze (`emu_test.py`)
- **Poprawne dekodowanie 10-stopniowej mocy RF:** w trybie 10-stopniowym `TR-Q7III` wysyła `rx_buf[4] = 0..90` (już po odjęciu `10`), a w 9-stopniowym `10..90`. Dekoder rozróżnia tryb lampy (`9 STOP` vs `10 STOP`/`10 EXT`) i prawidłowo osiąga pełne **`10.0`**.
- **Spójność `t0.5` i pokrętła `PROP`:** przepisano rysowanie `t0.5` (wcześniejsze odczyty wprost z oryginalnej tablicy pomijały mapowanie trybu) oraz dodano brakujący zaczep `PROP` przy kręceniu pokrętłem w dół na `HD-601`.
- **Widoczność plakietki `STROBO`:** naprawiono warunek strony menu na `HD-601` i zapobieganie nadpisywaniu plakietki przez funkcję rysowania linii `t0.5`.

---

## Dokumentacja techniczna

- 📡 [**Protokół radiowy Jinbei 2.4 GHz**](docs/PROTOCOL.md) — warstwa fizyczna (nRF24L01+/BK2423/Si24R1), Pipe 0 / Pipe 1, format ramek `0xB0` i `0xB1..0xBA`, różnice `9 STOP` vs `10 STOP`, analiza latencji i stabilności synchronizacji.
- ⚡ [**Czasy błysku (`t0.5`), tablice IGBT i korekcja barwy**](docs/IGBT_AND_FLASH_DURATION.md) — pełna tabela `t0.5` (`1.0–9.0`), czasy odcięcia IGBT w Freeze dla 4 modeli, opis kluczowania PWM (choppingu) IGBT w trybie Normal oraz przeliczone tablice `10 EXT`.

---

## Sprzęt i budżet pamięci

- **MCU:** Fujitsu / Cypress (Infineon) **FM3 ARM Cortex-M3** (`MB9BFxxx`), **`72 MHz`**, **`256 KB` Flash** (`64 KB` bootloader USB + aplikacja + wolna pamięć).
- **Wykorzystanie *dead-code caves* (po ostatniej kompilacji):**
  - `HD-601` (`139 200` B): `cave` `2726 / 3044` B, `cave2` `972 / 1636` B
  - `MSN III 400 / 600 / 800` (`145 784` B): `cave` `2090 / 2108` B, `cave2` `1424 / 1440` B, `cave3` `476 / 480` B

---

## Struktura repozytorium

```text
.
├── docs/
│   ├── PROTOCOL.md                 # Pełna analiza protokołu 2.4 GHz
│   └── IGBT_AND_FLASH_DURATION.md  # Tablice t0.5, IGBT, PWM korekcji barwy i 10 EXT
├── patched/
│   ├── HD-601-V.40-20200103_custom.bin
│   ├── MSNIII400_v41_20200102Jinbei_custom.bin
│   ├── MSNIII600_v41_20200102Jinbei_custom.bin
│   ├── MSNIII800_v41_20200102Jinbei_custom.bin
│   └── *_modlamp_fix.bin           # Pierwsza minimalna łatka (tylko 2× NOP)
├── disasm_tool.py                  # Pomocnik do deasemblacji obrazów FM3 / STM32
├── patch_fw.py                     # Minimalny patch v1 (tylko lampa modelująca)
├── patch_fw_v2.py                  # Główny skrypt budujący pełne custom firmware
└── emu_test.py                     # Testy jednostkowe w emulatorze Unicorn (Cortex-M3)
```

---

## Budowanie i weryfikacja

Wymagania: Python 3, `arm-none-eabi` / LLVM (`objdump`, `clang` lub `as` używane przez `patch_fw_v2.py`) oraz oryginalne pliki firmware producenta (nie są dołączone do repozytorium).

```bash
# Budowa wszystkich 4 obrazów + weryfikacja punktów zaczepienia przez objdump
python3 patch_fw_v2.py

# Testy w emulatorze CPU Unicorn
python3 -m venv .venv_emu
./.venv_emu/bin/pip install unicorn
./.venv_emu/bin/python emu_test.py
```

---

## Wgrywanie na lampę

1. Podłącz lampę do komputera przez USB (pojawi się jako dysk wymienny).
2. Skopiuj odpowiedni plik `*_custom.bin` z katalogu `patched/` (dla **MSN III** dopasuj dokładnie wariant mocy: `400`, `600` lub `800`).
3. Zrestartuj lampę — bootloader automatycznie przeprowadzi aktualizację.
4. Na lampie ustaw tryb bezprzewodowy **`JINBEI`** (`TTL-ALL`), zgodny kanał i grupę co `TR-Q7III`, oraz dopasuj tryb `9 STOP` / `10 STOP` / `10 EXT` do ustawienia nadajnika.

---

## Uwagi i zastrzeżenia

- Projekt ma charakter badawczo-edukacyjny. Oryginalne pliki firmware producenta nie są dystrybuowane w tym repozytorium.
- Wgrywanie zmodyfikowanego firmware odbywa się na własne ryzyko.
- Najnowsze poprawki (`10 STOP` decode, `t0.5`, plakietka `STROBO`) zostały zweryfikowane statycznie (`objdump`) oraz w emulatorze `Unicorn` (`HD-601` i `MSN III 400`). Na rzeczywistej lampie warto dodatkowo przetestować `10 EXT` na mocach `1.0–1.9`.
