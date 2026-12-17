# My Orange România pentru Home Assistant

Integrare custom (neoficială) care aduce în Home Assistant datele din contul **My Orange**:

**Pe cont:** sold de plată, ultima factură (sumă și dată), scadență, următoarea factură,
puncte Thank You și valoarea lor, rate, istoric tranzacții.

**Pe fiecare număr:** abonament, cost lunar, stare linie, date / minute / SMS rămase,
data până la care sunt valabile resursele, data de la care poți face upgrade.

## Instalare (HACS)
1. HACS → ⋮ → **Custom repositories** → adaugă URL-ul acestui repository, categoria **Integration**.
2. Instalează **My Orange România** și repornește Home Assistant.
3. Settings → Devices & Services → Add Integration → **My Orange România**,
   apoi intră cu e-mailul (sau numărul de telefon) și parola My Orange.

Instalare manuală: copiază `custom_components/myorange_ro/` în `config/custom_components/` și repornește.

## Cum funcționează
- Login ca aplicația MyOrange (OAuth cu refresh token), fără cookie-uri sau reCAPTCHA.
  Parola îți e cerută din nou doar dacă o schimbi.
- Actualizare implicit la o oră (configurabil din **Configure**, 1–24 ore).
- Doar citire: nu face plăți și nu modifică nimic în cont.

Neafiliat cu Orange. Fluxul de login și endpoint-urile sunt preluate din
[pant3ras/ha-orange-ro](https://github.com/pant3ras/ha-orange-ro) și
HAForgeLabs/utilitati_romania (ambele MIT), vezi `NOTICE`.
