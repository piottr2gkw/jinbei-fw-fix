# Czasy błysku (`t0.5`), tablice IGBT i korekcja temperatury barwowej

Analiza na podstawie deasemblacji `HD-601-V.40-20200103.bin` oraz `MSNIII400/600/800_v41_20200102Jinbei.bin`.

---

## 1. Skala czasu MCU

- **MCU:** Fujitsu / Cypress (Infineon) **FM3 ARM Cortex-M3** (`MB9BFxxx`), kwarc `4 MHz`, PLL ×18 → **`HCLK = 72 MHz`**.
- **Pętla opóźniająca IGBT:** `HD-601 @ 0x10378(N)`, `MSN III @ 0x10B18(N)`.
- Wykonuje `N / 2` iteracji po ~14 cykli → ok. **`0.1 µs` na 1 jednostkę `N`** (`N = 10` ≈ `1 µs`, `N = 1000` ≈ `100 µs`).
- Główny bank kondensatorów jest ładowany do **stałego wysokiego napięcia** niezależnie od mocy — cała regulacja mocy i korekcja barwy odbywa się wyłącznie przez sterowanie bramką **IGBT**.

---

## 2. Tablica wyświetlanego `t0.5` w trybie Freeze (oryginał `1.0` – `9.0`)

- `HD-601`: adres **`0x00024B8E`** (offset `0x14B8E`)
- `MSN III 400/600/800`: adres **`0x00032448`** (offset `0x22448`)
- Identyczna co do bajtu we wszystkich 4 modelach: 81 wartości `uint16_t` LE (mianownik ułamka `1/X`).

| Moc (ułamek) | `.0` | `.1` | `.2` | `.3` | `.4` | `.5` | `.6` | `.7` | `.8` | `.9` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1.x** (`1/256`) | `1/19000` | `1/18700` | `1/18400` | `1/18100` | `1/17800` | `1/17500` | `1/17200` | `1/16900` | `1/16600` | `1/16300` |
| **2.x** (`1/128`) | `1/16000` | `1/15700` | `1/15400` | `1/15100` | `1/14800` | `1/14500` | `1/14200` | `1/13900` | `1/13600` | `1/13300` |
| **3.x** (`1/64`) | `1/13000` | `1/12700` | `1/12400` | `1/12100` | `1/11800` | `1/11500` | `1/11200` | `1/10900` | `1/10600` | `1/10300` |
| **4.x** (`1/32`) | `1/10000` | `1/9700` | `1/9400` | `1/9100` | `1/8800` | `1/8500` | `1/8200` | `1/7900` | `1/7600` | `1/7300` |
| **5.x** (`1/16`) | `1/7000` | `1/6800` | `1/6600` | `1/6400` | `1/6200` | `1/6000` | `1/5800` | `1/5600` | `1/5400` | `1/5200` |
| **6.x** (`1/8`) | `1/5000` | `1/4800` | `1/4600` | `1/4400` | `1/4200` | `1/4000` | `1/3800` | `1/3600` | `1/3400` | `1/3200` |
| **7.x** (`1/4`) | `1/3000` | `1/2830` | `1/2660` | `1/2490` | `1/2320` | `1/2150` | `1/1980` | `1/1810` | `1/1640` | `1/1470` |
| **8.x** (`1/2`) | `1/1300` | `1/1230` | `1/1160` | `1/1090` | `1/1020` | `1/950` | `1/880` | `1/810` | `1/740` | `1/670` |
| **9.0** (`1/1`) | `1/600` | — | — | — | — | — | — | — | — | — |

*(W zmodyfikowanym firmware przy mocy `5.4` wyświetlany jest easter egg `1/piotrek`.)*

---

## 3. Czasy odcięcia IGBT — tryb **Freeze** (pojedynczy impuls)

- `HD-601`: `u16[81]` pod `0x24AD8`
- `MSN III 400 / 600 / 800`: `u32[81]` pod `0x260F0` (jedyna merytoryczna różnica między binarkami 400/600/800 to właśnie tablice IGBT i cyfra modelu)

| Moc | `HD-601` | `MSN III 400` | `MSN III 600` | `MSN III 800` | Wyświetlane `t0.5` |
|---:|---:|---:|---:|---:|---:|
| **1.0** | `460` (`46.0 µs`) | `365` (`36.5 µs`) | `355` (`35.5 µs`) | `399` (`39.9 µs`) | `1/19000 s` (`53 µs`) |
| **2.0** | `550` (`55.0 µs`) | `434` (`43.4 µs`) | `450` (`45.0 µs`) | `513` (`51.3 µs`) | `1/16000 s` (`63 µs`) |
| **3.0** | `698` (`69.8 µs`) | `525` (`52.5 µs`) | `601` (`60.1 µs`) | `688` (`68.8 µs`) | `1/13000 s` (`77 µs`) |
| **4.0** | `959` (`95.9 µs`) | `702` (`70.2 µs`) | `857` (`85.7 µs`) | `966` (`96.6 µs`) | `1/10000 s` (`100 µs`) |
| **5.0** | `1498` (`149.8 µs`) | `1044` (`104.4 µs`) | `1257` (`125.7 µs`) | `1498` (`149.8 µs`) | `1/7000 s` (`143 µs`) |
| **6.0** | `2314` (`231.4 µs`) | `1583` (`158.3 µs`) | `2025` (`202.5 µs`) | `2361` (`236.1 µs`) | `1/5000 s` (`200 µs`) |
| **7.0** | `4291` (`429.1 µs`) | `2859` (`285.9 µs`) | `3783` (`378.3 µs`) | `4581` (`458.1 µs`) | `1/3000 s` (`333 µs`) |
| **8.0** | `8825` (`882.5 µs`) | `5527` (`552.7 µs`) | `7679` (`767.9 µs`) | `9414` (`941.4 µs`) | `1/1300 s` (`769 µs`) |
| **9.0** | `31000` (`3.10 ms`) | `17193` (`1.72 ms`) | `27088` (`2.71 ms`) | `31422` (`3.14 ms`) | `1/600 s` (`1.67 ms`) |

W trybie **Freeze** ostry pojedynczy impuls odcina błysk zaraz po gorącym piku początkowym (plazma ksenonowa → silna składowa niebieska/UV, nawet 6500–8000 K), bez cieplejszego „ogona” wyładowania.

---

## 4. Korekcja temperatury barwowej w trybie **Normal** (kluczowanie PWM IGBT)

Tryb **Normal** używa dwóch osobnych tablic (`Norm_Cnt`: `HD-601 @ 0x24994` / `MSN III @ 0x25FAA` oraz `Norm_Ton`: `HD-601 @ 0x24A36` / `MSN III @ 0x2604C`), aby przez **przerywanie prądu (chopping) z niskim wypełnieniem (5–33%)** ograniczyć gęstość prądu w plazmie i utrzymać barwę w okolicach **~5500 K** — kosztem ~5–10× dłuższego czasu błysku.

### `HD-601`
| Zakres mocy | Strategia | Okres PWM |
| :--- | :--- | :--- |
| **`1.0–4.9`** | Czysty PWM: `N = Norm_Cnt` cykli (`3–4`), `ON = Norm_Ton` | `700` (~`70 µs`, `~14.3 kHz`) |
| **`5.0–6.9`** | Faza ciągła `N × Norm_Ton` (`N = 7`) + **`4 × N = 28`** cykli PWM (`ON = Norm_Ton / 2`) | `525` (~`52.5 µs`, `~19 kHz`) |
| **`7.0–9.0`** | Faza ciągła `N × Norm_Ton` (`N = 23`) + **`2 × N = 46`** cykli PWM (`ON = Norm_Ton / 2`) | `525` (~`52.5 µs`, `~19 kHz`) |

### `MSN III 400 / 600 / 800`
| Zakres mocy | Strategia | Okres PWM |
| :--- | :--- | :--- |
| **`1.0–6.9`** | Czysty PWM: `N = Norm_Cnt` cykli (`3–5` dla 400/600, do `10` dla 800), `ON = Norm_Ton` | `1050` (~`105 µs`, `~9.5 kHz`) |
| **`7.0–8.9`** | Faza ciągła `N × Norm_Ton` (`N = 15`) + **`6 × N = 90`** cykli PWM (`ON = Norm_Ton / 2`) | `582` (~`58.2 µs`, `~17.2 kHz`) |
| **`9.0`** | Pojedynczy impuls z tablicy Freeze (`0x260F0[80]`) — naturalne rozładowanie kondensatora | — |

### Tryb **HSS**
W trybie HSS obie lampy generują ok. `192–220` impulsów PWM o okresie `340` (~`34 µs`, `~29.4 kHz`), w których szerokość impulsu liniowo **rośnie** w kolejnych cyklach, aby kompensować spadek napięcia na kondensatorze w trakcie przebiegu migawki.

---

## 5. Rozszerzone tablice `10 EXT` (moc `1.0` – `1.9`)

W trybie **`10 EXT`** wartości `2.0–10.0` mapują się 1:1 na oryginalne indeksy `0..80`, a dla dodatkowego stopnia **`1.0–1.9`** (poniżej oryginalnego minimum, powyżej progu jonizacji palnika ~`30 µs`) używane są przeliczone tablice:

| Model | Freeze `1.0` .. `1.9` (`N`) | Normal `Ton` `1.0` .. `1.9` | Normal `Cnt` | Wyświetlane `t0.5` |
| :--- | :---: | :---: | :---: | :---: |
| **`HD-601`** | `405 .. 454` (`40.5–45.4 µs`) | `140 .. 167` | `2` | `1/22000 .. 1/19300 s` |
| **`MSN III 400`** | `325 .. 361` (`32.5–36.1 µs`) | `108 .. 126` | `2` | `1/22000 .. 1/19300 s` |
| **`MSN III 600`** | `305 .. 350` (`30.5–35.0 µs`) | `128 .. 149` | `2` | `1/22000 .. 1/19300 s` |
| **`MSN III 800`** | `340 .. 394` (`34.0–39.4 µs`) | `138 .. 160` | `2` | `1/22000 .. 1/19300 s` |
