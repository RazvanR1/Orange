# My Orange România – Home Assistant

🇷🇴 [Română](#română) · 🇬🇧 [English](#english)

---

## Română

Integrare custom (neoficială) care aduce în Home Assistant datele din contul **My Orange**.

**Pe cont:** sold de plată, ultima factură (sumă și dată), scadență, următoarea factură,
puncte Thank You și valoarea lor, rate, istoric tranzacții.

**Pe fiecare număr:** abonament, cost lunar, stare linie, date / minute / SMS rămase,
data până la care sunt valabile resursele, data de la care poți face upgrade.

### Instalare (HACS)
1. HACS → ⋮ → **Custom repositories** → adaugă URL-ul acestui repository, categoria **Integration**.
2. Instalează **My Orange România** și repornește Home Assistant.
3. Settings → Devices & Services → Add Integration → **My Orange România**,
   apoi intră cu e-mailul (sau numărul de telefon) și parola My Orange.

Instalare manuală: copiază `custom_components/myorange_ro/` în `config/custom_components/` și repornește.

### Cum funcționează
- Login ca aplicația MyOrange (OAuth cu refresh token), fără cookie-uri sau reCAPTCHA.
  Parola îți e cerută din nou doar dacă o schimbi.
- Actualizare implicit la o oră (configurabil din **Configure**, 1–24 ore).
- Doar citire: nu face plăți și nu modifică nimic în cont.

Neafiliat cu Orange. Fluxul de login și endpoint-urile sunt preluate din
[pant3ras/ha-orange-ro](https://github.com/pant3ras/ha-orange-ro) și
HAForgeLabs/utilitati_romania (ambele MIT), vezi `NOTICE`.

---

## English

Unofficial custom integration that brings your **My Orange** (Orange Romania) account data into Home Assistant.

**Per account:** balance due, last bill (amount and date), due date, next bill date,
Thank You points and their value, installments, transaction history.

**Per phone line:** subscription, monthly fee, line status, remaining data / minutes / SMS,
resources valid-until date, phone upgrade eligibility date.

### Installation (HACS)
1. HACS → ⋮ → **Custom repositories** → add this repository's URL, category **Integration**.
2. Install **My Orange România** and restart Home Assistant.
3. Settings → Devices & Services → Add Integration → **My Orange România**,
   then sign in with your My Orange e-mail (or phone number) and password.

Manual install: copy `custom_components/myorange_ro/` into `config/custom_components/` and restart.

### How it works
- Signs in the same way the MyOrange app does (OAuth with a refresh token), no cookies or reCAPTCHA.
  You are only asked for the password again if you change it.
- Updates every hour by default (configurable under **Configure**, 1–24 hours).
- Read-only: it never makes payments or changes anything on the account.

Not affiliated with Orange. The login flow and endpoints are based on
[pant3ras/ha-orange-ro](https://github.com/pant3ras/ha-orange-ro) and
HAForgeLabs/utilitati_romania (both MIT), see `NOTICE`.
