import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from threading import Thread
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask

# ==============================================================================
# 1. SERWER FLASK (utrzymanie aktywności na Renderze 24/7)
# ==============================================================================
app = Flask("")


@app.route("/")
def home():
  return "LSC Kadra, Tickety & Odznaki Bot działa 24/7!"


def run_flask():
  port = int(os.environ.get("PORT", 10000))
  app.run(host="0.0.0.0", port=port)


def keep_alive():
  t = Thread(target=run_flask, daemon=True)
  t.start()


# ==============================================================================
# 2. KONFIGURACJA LSC (OSLORP) + SUPABASE
# ==============================================================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Konfiguracja Supabase (z Render -> Environment)
SUPABASE_URL = (
    os.getenv("SUPABASE_URL") or "https://jhqzpxhwmuapqayfeclw.supabase.co"
).rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_KEY") or ""
SUPABASE_TABLE = "lsc_badges_state"
SUPABASE_ROW_ID = "main"

# Rola TAZER nadawana po wymianie 2 plusów
ROLA_TAZER_ID = 1358490737301389372

# Role Zarządu LSC (tickety + zatwierdzanie plusów od Inż. + "Cofnij minus" + odznaki + kadra)
ROLE_ZARZADU = {
    1143211475637387407,  # Zarząd LSC
}
ROL_PING_ZARZAD_ID = 1143211475637387407

# Role Inżynierów (ich /plus i /plusy wymagają zatwierdzenia przez Zarząd)
ROLE_INZYNIER = {
    1300900654323339295,
    1386424398759723019,
}

# Role nadawane przyciskiem "Nadaj job" na Ticket Raport
ROLE_JOB_RAPORT: list[int] = [
    1100855989256863764,
    1100859820602560613,
]

# Kategoria na której otwierają się nowe tickety
KATEGORIA_TICKETY_ID = 1104250599878430790

# Kanały docelowe LSC
KANAL_PLUSY_MINUSY_POCHWALY_ID = 1578914399874449540
KANAL_LOGI_KOMEND_ID = 1574058576064815256
KANAL_ODZNAKI_ID = 1579129256435523594
KANAL_POTWIERDZEN_W_GRZE_ID = 1580247082361421905
KANAL_AWANSE_DEGRADY_ID = 1104249507786530916

# Hierarchia stopni (od najwyższego do najniższego)
STOPIE_HIERARCHIA: list[dict] = [
    {
        "key": "szef",
        "nazwa": "Szef",
        "role_id": 1100715969439084575,
        "category_id": 1170443824582107319,
        "badge_section_key": "r_00_01",
        "min_nr": 0,
        "max_nr": 1,
        "zmienia_odznake": True,
    },
    {
        "key": "zastepca",
        "nazwa": "Zastępca",
        "role_id": 1100716192701878333,
        "category_id": 1170444989793308712,
        "badge_section_key": "r_02_03",
        "min_nr": 2,
        "max_nr": 3,
        "zmienia_odznake": True,
    },
    {
        "key": "asystent",
        "nazwa": "Asystent",
        "role_id": 1100716295806275668,
        "category_id": 1257428499820580864,
        "badge_section_key": "r_04_06",
        "min_nr": 4,
        "max_nr": 6,
        "zmienia_odznake": True,
    },
    {
        "key": "kierownik",
        "nazwa": "Kierownik",
        "role_id": 1100716566250791035,
        "category_id": 1170445629575671899,
        "badge_section_key": "r_07_09",
        "min_nr": 7,
        "max_nr": 9,
        "zmienia_odznake": True,
    },
    {
        "key": "inzynier",
        "nazwa": "Inżynier",
        "role_id": 1300900654323339295,
        "category_id": 1300898038151123054,
        "badge_section_key": "r_10_13",
        "min_nr": 10,
        "max_nr": 13,
        "zmienia_odznake": True,
    },
    {
        "key": "trial_inzynier",
        "nazwa": "Trial Inżynier",
        "role_id": 1386424398759723019,
        "category_id": 1170448021226536981,
        "badge_section_key": "r_1100855738324242523",
        "min_nr": 14,
        "max_nr": 29,
        "zmienia_odznake": False,
    },
    {
        "key": "majster",
        "nazwa": "Majster",
        "role_id": 1100855738324242523,
        "category_id": 1170448021226536981,
        "badge_section_key": "r_1100855738324242523",
        "min_nr": 14,
        "max_nr": 29,
        "zmienia_odznake": True,
    },
    {
        "key": "fachowiec",
        "nazwa": "Fachowiec",
        "role_id": 1100855741126017226,
        "category_id": 1170449391564374053,
        "badge_section_key": "r_1100855741126017226",
        "min_nr": 30,
        "max_nr": 49,
        "zmienia_odznake": True,
    },
    {
        "key": "starszy_mechanik",
        "nazwa": "Starszy mechanik",
        "role_id": 1100855739586719904,
        "category_id": 1170449943903883384,
        "badge_section_key": "r_1100855739586719904",
        "min_nr": 50,
        "max_nr": 69,
        "zmienia_odznake": True,
    },
    {
        "key": "mechanik",
        "nazwa": "Mechanik",
        "role_id": 1212508173269737512,
        "category_id": 1212283966468399135,
        "badge_section_key": "r_1212508173269737512",
        "min_nr": 70,
        "max_nr": 98,
        "zmienia_odznake": True,
    },
    {
        "key": "mlodszy_mechanik",
        "nazwa": "Młodszy mechanik",
        "role_id": 1100855942725251112,
        "category_id": 1170450644084215858,
        "badge_section_key": "r_1100855942725251112",
        "min_nr": 99,
        "max_nr": 148,
        "zmienia_odznake": True,
    },
    {
        "key": "praktykant",
        "nazwa": "Praktykant",
        "role_id": 1100855989256863764,
        "category_id": 1170451148226961418,
        "badge_section_key": "r_1100855989256863764",
        "min_nr": 149,
        "max_nr": 200,
        "zmienia_odznake": True,
    },
]

# Lokalny plik awaryjny / cache (gdy Supabase niedostępny)
PLIK_STANU_ODZNAK = Path("stan_odznak.json")

# Logo LSC wrzucone w katalog projektu
LOGO_LSC_PATH = Path("logolsc.png")

# Mapowanie zakresów odznak -> pingi ról (bez dopisywania zakresów w tekście rangi)
RECZNIE_RANGI_ODZNAK: list[dict] = [
    {
        "key": "r_00_01",
        "role_id": 1100715969439084575,
        "nazwa": "Szef",
        "min_nr": 0,
        "max_nr": 1,
    },
    {
        "key": "r_02_03",
        "role_id": 1100716192701878333,
        "nazwa": "Zastępca",
        "min_nr": 2,
        "max_nr": 3,
    },
    {
        "key": "r_04_06",
        "role_id": 1100716295806275668,
        "nazwa": "Asystent",
        "min_nr": 4,
        "max_nr": 6,
    },
    {
        "key": "r_07_09",
        "role_id": 1100716566250791035,
        "nazwa": "Kierownik",
        "min_nr": 7,
        "max_nr": 9,
    },
    {
        "key": "r_10_13",
        "role_id": 1300900654323339295,
        "nazwa": "Inż.",
        "min_nr": 10,
        "max_nr": 13,
    },
    {
        "key": "r_1100855738324242523",
        "role_id": 1100855738324242523,
        "nazwa": "Majster",
        "min_nr": 14,
        "max_nr": 29,
    },
    {
        "key": "r_1100855741126017226",
        "role_id": 1100855741126017226,
        "nazwa": "Fachowiec",
        "min_nr": 30,
        "max_nr": 49,
    },
    {
        "key": "r_1100855739586719904",
        "role_id": 1100855739586719904,
        "nazwa": "Starszy mechanik",
        "min_nr": 50,
        "max_nr": 69,
    },
    {
        "key": "r_1212508173269737512",
        "role_id": 1212508173269737512,
        "nazwa": "Mechanik",
        "min_nr": 70,
        "max_nr": 98,
    },
    {
        "key": "r_1100855942725251112",
        "role_id": 1100855942725251112,
        "nazwa": "Młodszy mechanik",
        "min_nr": 99,
        "max_nr": 148,
    },
    {
        "key": "r_1100855989256863764",
        "role_id": 1100855989256863764,
        "nazwa": "Praktykant",
        "min_nr": 149,
        "max_nr": 200,
    },
]

# Czas po którym znika ghost ping (w sekundach)
CZAS_GHOST_PING_SEKUND = 3

# Role uprawnione do komend kadrowych (/plus, /minus, /pochwala)
ROLE_PLUSY_MINUSY_POCHWALY = ROLE_ZARZADU | ROLE_INZYNIER

# Opcjonalny baner pod menu ticketów (np. raw link z GitHuba; None = bez obrazka)
BANNER_TICKETY_URL: str | None = None

# Szeroka linia + niewidoczny rozpychacz wymuszający stałą maksymalną szerokość embeda
LINIA_SZEROKA = "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
MAX_SZEROKOSC_SPACER = "\u2800" * 48
LINIA_ODZNAKI_KOMPAKT = "━━━━━━━━━━━━━━━━━━━━━━━"

# Spójna paleta kolorów LSC
KOLOR_LSC_CZERWONY = discord.Color.from_str("#E74C3C")
KOLOR_LSC_ZIELONY = discord.Color.from_str("#2ECC71")
KOLOR_LSC_NIEBIESKI = discord.Color.from_str("#3498DB")
KOLOR_LSC_ZLOTO = discord.Color.from_str("#F1C40F")
KOLOR_LSC_FIOLET = discord.Color.from_str("#9B59B6")

# Role plusów (1+ .. 20+, limit 20/20)
ROLE_PLUSOW: list[tuple[int, int]] = [
    (1, 1312836984279928935),
    (2, 1312837295128182904),
    (3, 1312837297820930100),
    (4, 1312837301478490183),
    (5, 1312838647053029448),
    (6, 1312838658872840244),
    (7, 1312838666938224670),
    (8, 1312838669161468046),
    (9, 1312838671879241770),
    (10, 1312838674454417599),
    (11, 1312838676275007508),
    (12, 1312838679106031657),
    (13, 1312838681479872603),
    (14, 1312838683615039499),
    (15, 1312838686483943514),
    (16, 1574055740794998804),
    (17, 1574055752174149742),
    (18, 1574055761363869766),
    (19, 1574055775008063488),
    (20, 1574055767743668384),
]

# Role minusów (1/3 .. 3/3)
ROLE_MINUSOW: list[tuple[int, str, int]] = [
    (1, "1/3", 1112439531505987665),
    (2, "2/3", 1112439530499362876),
    (3, "3/3", 1112439529538863245),
]

# Role pochwał (1/2, 2/2)
ROLE_POCHWAL: list[tuple[int, str, int]] = [
    (1, "1/2", 1417573452805570701),
    (2, "2/2", 1417573797170516008),
]

# Aktywne zadania odliczania do zamknięcia ticketu: {channel_id: asyncio.Task}
AKTYWNE_ZAMYKANIE_TICKETOW: dict[int, asyncio.Task] = {}


# ==============================================================================
# 3. FUNKCJE POMOCNICZE I LOGIKA RÓL
# ==============================================================================
def wymus_max_szerokosc_embeda(embed: discord.Embed) -> discord.Embed:
  """Wymusza stałą maksymalną szerokość embeda na Discordzie niezależnie od treści."""
  stopka_max = f"\n{LINIA_SZEROKA}\n{MAX_SZEROKOSC_SPACER}"
  opis = embed.description or ""
  if MAX_SZEROKOSC_SPACER not in opis:
    embed.description = f"{opis}{stopka_max}" if opis else MAX_SZEROKOSC_SPACER
  return embed


def czy_zarzad(user: discord.abc.User | discord.Member) -> bool:
  if not isinstance(user, discord.Member):
    return False
  return (
      not {role.id for role in user.roles}.isdisjoint(ROLE_ZARZADU)
      or user.guild_permissions.administrator
  )


def czy_tylko_inzynier(user: discord.abc.User | discord.Member) -> bool:
  if not isinstance(user, discord.Member):
    return False
  if czy_zarzad(user):
    return False
  return not {role.id for role in user.roles}.isdisjoint(ROLE_INZYNIER)


def czy_kadra_pmp(user: discord.abc.User | discord.Member) -> bool:
  if not isinstance(user, discord.Member):
    return False
  return (
      not {role.id for role in user.roles}.isdisjoint(ROLE_PLUSY_MINUSY_POCHWALY)
      or user.guild_permissions.administrator
  )


def sprawdz_obecny_poziom_plusa(pracownik: discord.Member) -> int:
  user_role_ids = {r.id for r in pracownik.roles}
  obecny = 0
  for poziom, role_id in ROLE_PLUSOW:
    if role_id in user_role_ids and poziom > obecny:
      obecny = poziom
  return obecny


def sprawdz_obecny_poziom_minusa(pracownik: discord.Member) -> int:
  user_role_ids = {r.id for r in pracownik.roles}
  obecny = 0
  for poziom, _, role_id in ROLE_MINUSOW:
    if role_id in user_role_ids and poziom > obecny:
      obecny = poziom
  return obecny


def sprawdz_obecny_poziom_pochwaly(pracownik: discord.Member) -> int:
  user_role_ids = {r.id for r in pracownik.roles}
  obecny = 0
  for poziom, _, role_id in ROLE_POCHWAL:
    if role_id in user_role_ids and poziom > obecny:
      obecny = poziom
  return obecny


def format_ping_i_nick(member: discord.Member) -> str:
  czysty_nick = (
      member.display_name.replace("`", "'").replace("*", "").strip()
  )
  return f"{member.mention} (**{czysty_nick}**)"


def format_tylko_ping(member: discord.Member) -> str:
  return member.mention


def format_tylko_nick(member: discord.Member) -> str:
  czysty_nick = (
      member.display_name.replace("`", "'").replace("*", "").strip()
  )
  return f"**{czysty_nick}**"


def zbuduj_pingi_pracownikow(members: list[discord.Member]) -> str | None:
  pingi: list[str] = []
  for m in members:
    wzmianka = m.mention
    if wzmianka not in pingi:
      pingi.append(wzmianka)
  return " ".join(pingi) if pingi else None


def zbuduj_pingi_z_id(user_ids: list[int]) -> str | None:
  pingi: list[str] = []
  for uid in user_ids:
    wzmianka = f"<@{uid}>"
    if wzmianka not in pingi:
      pingi.append(wzmianka)
  return " ".join(pingi) if pingi else None


def wyodrebnij_wielu_czlonkow(
    tekst: str, guild: discord.Guild | None
) -> list[discord.Member]:
  if not guild or not tekst:
    return []
  ids = re.findall(r"(?:<@!?)?(\d{15,22})>?", tekst)
  wynik: list[discord.Member] = []
  widziane: set[int] = set()
  for raw_id in ids:
    uid = int(raw_id)
    if uid in widziane:
      continue
    widziane.add(uid)
    member = guild.get_member(uid)
    if member:
      wynik.append(member)
  return wynik


def czysta_wartosc_kodu(tekst: str) -> str:
  czysty = tekst.replace("`", "'").replace("**", "").replace("\n", " ").strip()
  return czysty if czysty else "Brak"


def format_wpis_loty_zwolnienie(
    tytul_akcji: str,
    member: discord.Member | None,
    nazwa_osoby: str,
    user_id: int | None,
    numer_odznaki: str | None,
    powod: str,
    zarzadzajacy: discord.Member | None = None,
) -> str:
  """Formatuje wpis loty / zwolnienia spójnie ze zmianami kadrowymi i plusami/minusami."""
  czysty_nick = nazwa_osoby.replace("`", "'").replace("*", "").strip()
  wzmianka = (
      member.mention
      if member
      else (f"<@{user_id}>" if user_id else f"**{czysty_nick}**")
  )
  nr_czysty = str(numer_odznaki).strip().strip("[]") if numer_odznaki else ""
  odznaka_txt = f"- [{nr_czysty}]" if nr_czysty else "brak"
  decyzja_linia = (
      f"\n↳ Decyzja {zarzadzajacy.mention}" if zarzadzajacy else ""
  )
  return (
      f"➖ {tytul_akcji} · {wzmianka} (**{czysty_nick}**)\n"
      f"↳ Odznaka: {odznaka_txt}\n"
      f"↳ Powód: *{powod}*{decyzja_linia}"
  )


async def _usun_wiadomosc_po_czasie(
    msg: discord.Message, opoznienie: float = CZAS_GHOST_PING_SEKUND
):
  try:
    await asyncio.sleep(opoznienie)
    await msg.delete()
  except (discord.NotFound, discord.Forbidden, asyncio.CancelledError):
    pass
  except Exception as e:
    print(f"Błąd usuwania ghost pingu: {e}")


async def wyslij_do_kanalu_pmp(
    guild: discord.Guild | None,
    embed: discord.Embed,
    ghost_ping_content: str | None = None,
    view: discord.ui.View | None = None,
):
  if not guild:
    return
  ch = guild.get_channel(KANAL_PLUSY_MINUSY_POCHWALY_ID)
  if isinstance(ch, discord.TextChannel):
    try:
      wymus_max_szerokosc_embeda(embed)

      if ghost_ping_content:
        ping_msg = await ch.send(
            content=ghost_ping_content,
            allowed_mentions=discord.AllowedMentions(
                users=True, roles=False, everyone=False
            ),
        )
        asyncio.create_task(_usun_wiadomosc_po_czasie(ping_msg))

      await ch.send(
          embed=embed,
          view=view,
          allowed_mentions=discord.AllowedMentions(
              users=True, roles=False, everyone=False
          ),
      )
    except Exception as e:
      print(f"Błąd wysyłania na kanał plusy/minusy/pochwały: {e}")


async def wyslij_do_kanalu_awansow(
    guild: discord.Guild | None,
    embed: discord.Embed,
    ghost_ping_content: str | None = None,
):
  if not guild:
    return
  ch = guild.get_channel(KANAL_AWANSE_DEGRADY_ID)
  if isinstance(ch, discord.TextChannel):
    try:
      wymus_max_szerokosc_embeda(embed)
      if ghost_ping_content:
        ping_msg = await ch.send(
            content=ghost_ping_content,
            allowed_mentions=discord.AllowedMentions(
                users=True, roles=False, everyone=False
            ),
        )
        asyncio.create_task(_usun_wiadomosc_po_czasie(ping_msg))

      await ch.send(
          embed=embed,
          allowed_mentions=discord.AllowedMentions(
              users=True, roles=True, everyone=False
          ),
      )
    except Exception as e:
      print(f"Błąd wysyłania na kanał awanse-degrady: {e}")


KANALY_LOGOW = {
    "kadry": (1587637170779459624, "👔", "LOG KADROWY", "#3498DB"),
    "plusy": (1587637207378825268, "⭐", "PLUSY / MINUSY", "#F1C40F"),
    "odznaki": (1587637242141216911, "🪪", "LOG ODZNAK", "#9B59B6"),
    "dostawy": (1587637278463885432, "🚚", "LOG DOSTAWY", "#E67E22"),
    "tickety": (1587637319912132638, "🎫", "LOG TICKETU", "#2ECC71"),
}


def rodzaj_logu(komenda: str) -> str | None:
  k = komenda.lower()
  if "odzn" in k and "nadaj_job ->" in k:
    return "odznaki"
  if k in ("awans", "degrad", "zwolnienie", "podsumowanie", "nadaj_job"):
    return "kadry"
  if any(s in k for s in ("plus", "minus", "pochwal", "tazer")):
    return "plusy"
  if "odzn" in k or k in ("zmiendane", "potwierdz_zmiane_w_grze"):
    return "odznaki"
  if k == "dostawa":
    return "dostawy"
  if k in ("close", "panel_ticketow"):
    return "tickety"
  return None


async def wyslij_log_komendy(
    guild: discord.Guild | None,
    wywolujacy: discord.Member,
    komenda: str,
    szczegoly: str,
):
  if not guild:
    return
  kanal_id, ikona, nazwa, kolor = KANALY_LOGOW.get(
      rodzaj_logu(komenda), (KANAL_LOGI_KOMEND_ID, "🛠️", "LOG KOMENDY", "#95A5A6")
  )
  ch = guild.get_channel(kanal_id)
  if not isinstance(ch, discord.TextChannel):
    print(f"Brak kanału logów {kanal_id}")
    return
  linie = "\n".join(f"▫️ {c.strip()}" for c in szczegoly.split(" | "))
  embed = discord.Embed(
      title=f"{ikona}  {nazwa}",
      description=linie[:4000],
      color=discord.Color.from_str(kolor),
      timestamp=datetime.now(timezone.utc),
  )
  embed.add_field(name="Wykonał", value=wywolujacy.mention, inline=True)
  embed.add_field(name="Akcja", value=f"`{komenda}`", inline=True)
  embed.set_thumbnail(url=wywolujacy.display_avatar.url)
  embed.set_footer(text="Los Santos Customs  •  Rejestr zdarzeń")
  try:
    await ch.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
  except discord.HTTPException as e:
    print(f"Błąd wysyłania logu: {e}")


async def nadaj_plusy_pracownikowi(
    guild: discord.Guild,
    pracownik: discord.Member,
    nadajacy: discord.Member,
    ilosc: int = 1,
) -> tuple[bool, int, int, str]:
  ilosc = max(1, int(ilosc))
  user_role_ids = {r.id for r in pracownik.roles}
  obecny_poziom = sprawdz_obecny_poziom_plusa(pracownik)

  if obecny_poziom >= 20:
    return False, 20, 0, "Limit 20/20 plusów osiągnięty"

  nowy_poziom = min(20, obecny_poziom + ilosc)
  faktycznie_dodano = nowy_poziom - obecny_poziom
  nowa_rola_id = dict(ROLE_PLUSOW)[nowy_poziom]
  nowa_rola = guild.get_role(nowa_rola_id)
  if not nowa_rola:
    return (
        False,
        obecny_poziom,
        0,
        f"Brak roli dla {nowy_poziom}+ na serwerze",
    )

  role_do_zdjecia: list[discord.Role] = []
  for poziom, role_id in ROLE_PLUSOW:
    if poziom != nowy_poziom and role_id in user_role_ids:
      rola = guild.get_role(role_id)
      if rola:
        role_do_zdjecia.append(rola)

  try:
    if role_do_zdjecia:
      await pracownik.remove_roles(
          *role_do_zdjecia,
          reason=(
              f"Zmiana plusa na {nowy_poziom}+ (+{faktycznie_dodano}) przez"
              f" {nadajacy.display_name}"
          ),
      )
    if nowa_rola not in pracownik.roles:
      await pracownik.add_roles(
          nowa_rola,
          reason=(
              f"Nadanie +{faktycznie_dodano} plusów ({nowy_poziom}+) przez"
              f" {nadajacy.display_name}"
          ),
      )
  except discord.Forbidden:
    return False, obecny_poziom, 0, "Brak uprawnień bota do zmiany ról"

  return (
      True,
      nowy_poziom,
      faktycznie_dodano,
      f"Nadano +{faktycznie_dodano} ({nowy_poziom}/20)",
  )


async def zabierz_plusy_pracownikowi(
    guild: discord.Guild,
    pracownik: discord.Member,
    powod: str = "Wymiana na rolę TAZER",
    ilosc: int = 2,
) -> tuple[bool, int, int, int, str]:
  ilosc = max(1, int(ilosc))
  user_role_ids = {r.id for r in pracownik.roles}
  poprzedni_poziom = sprawdz_obecny_poziom_plusa(pracownik)
  faktycznie_zabrano = min(poprzedni_poziom, ilosc)
  nowy_poziom = max(0, poprzedni_poziom - ilosc)

  role_plusowe_do_zdjecia: list[discord.Role] = []
  for poziom, role_id in ROLE_PLUSOW:
    if poziom != nowy_poziom and role_id in user_role_ids:
      rola = guild.get_role(role_id)
      if rola:
        role_plusowe_do_zdjecia.append(rola)

  nowa_rola_plus: discord.Role | None = None
  if nowy_poziom > 0:
    nowa_rola_plus = guild.get_role(dict(ROLE_PLUSOW)[nowy_poziom])

  try:
    if role_plusowe_do_zdjecia:
      await pracownik.remove_roles(
          *role_plusowe_do_zdjecia,
          reason=f"{powod} (stan plusów: {poprzedni_poziom} -> {nowy_poziom})",
      )
    if nowa_rola_plus and nowa_rola_plus not in pracownik.roles:
      await pracownik.add_roles(
          nowa_rola_plus,
          reason=f"{powod} (ustawiono {nowy_poziom}/20)",
      )
  except discord.Forbidden:
    return (
        False,
        poprzedni_poziom,
        nowy_poziom,
        0,
        "Brak uprawnień bota do zmiany ról plusów",
    )

  return (
      True,
      poprzedni_poziom,
      nowy_poziom,
      faktycznie_zabrano,
      f"Zabrano -{faktycznie_zabrano} plusów ({poprzedni_poziom}/20 -> {nowy_poziom}/20)",
  )


async def nadaj_minusy_pracownikowi(
    guild: discord.Guild,
    pracownik: discord.Member,
    nadajacy: discord.Member,
    ilosc: int = 1,
) -> tuple[bool, int, str, int, str]:
  ilosc = max(1, int(ilosc))
  user_role_ids = {r.id for r in pracownik.roles}
  obecny_poziom = sprawdz_obecny_poziom_minusa(pracownik)
  obecna_etykieta = f"{obecny_poziom}/3"

  if obecny_poziom >= 3:
    return (
        False,
        3,
        "3/3",
        0,
        "Pracownik posiada już maksymalny próg 3/3 minusów",
    )

  nowy_poziom = min(3, obecny_poziom + ilosc)
  faktycznie_dodano = nowy_poziom - obecny_poziom
  nowa_etykieta, nowa_rola_id = next(
      (etykieta, rid)
      for p, etykieta, rid in ROLE_MINUSOW
      if p == nowy_poziom
  )
  nowa_rola = guild.get_role(nowa_rola_id)
  if not nowa_rola:
    return (
        False,
        obecny_poziom,
        obecna_etykieta,
        0,
        f"Brak roli dla {nowa_etykieta} na serwerze",
    )

  role_do_zdjecia: list[discord.Role] = []
  for poziom, _, role_id in ROLE_MINUSOW:
    if poziom != nowy_poziom and role_id in user_role_ids:
      rola = guild.get_role(role_id)
      if rola:
        role_do_zdjecia.append(rola)

  try:
    if role_do_zdjecia:
      await pracownik.remove_roles(
          *role_do_zdjecia,
          reason=(
              f"Zmiana minusa na {nowa_etykieta} (+{faktycznie_dodano}) przez"
              f" {nadajacy.display_name}"
          ),
      )
    if nowa_rola not in pracownik.roles:
      await pracownik.add_roles(
          nowa_rola,
          reason=(
              f"Nadanie +{faktycznie_dodano} minusów ({nowa_etykieta}) przez"
              f" {nadajacy.display_name}"
          ),
      )
  except discord.Forbidden:
    return (
        False,
        obecny_poziom,
        obecna_etykieta,
        0,
        "Brak uprawnień bota do zmiany ról",
    )

  return (
      True,
      nowy_poziom,
      nowa_etykieta,
      faktycznie_dodano,
      f"Nadano +{faktycznie_dodano} ({nowa_etykieta})",
  )


async def cofnij_minus_pracownikowi(
    guild: discord.Guild,
    pracownik: discord.Member,
    zarzadzajacy: discord.Member,
    ilosc: int = 1,
) -> tuple[bool, int, str, str]:
  obecny = sprawdz_obecny_poziom_minusa(pracownik)
  if obecny <= 0:
    return False, 0, "0/3", "Pracownik nie posiada żadnego minusa"

  # Poziom liczony od razu: role w pamięci bota nie odświeżają się natychmiast
  nowy = max(0, obecny - max(1, ilosc))
  etykieta = f"{nowy}/3"
  nowa_rola = None
  if nowy > 0:
    nowa_rola = guild.get_role(next(r for p, _, r in ROLE_MINUSOW if p == nowy))
    if not nowa_rola:
      return False, obecny, f"{obecny}/3", f"Brak roli dla {etykieta}"

  posiadane = {r.id for r in pracownik.roles}
  do_zdjecia = [
      rola
      for p, _, rid in ROLE_MINUSOW
      if p != nowy and rid in posiadane and (rola := guild.get_role(rid))
  ]
  powod = f"Cofnięcie minusa przez {zarzadzajacy.display_name}"
  try:
    if nowa_rola and nowa_rola not in pracownik.roles:
      await pracownik.add_roles(nowa_rola, reason=powod)
    if do_zdjecia:
      await pracownik.remove_roles(*do_zdjecia, reason=powod)
  except discord.Forbidden:
    return False, obecny, f"{obecny}/3", "Brak uprawnień bota do zmiany ról"
  return True, nowy, etykieta, f"Usunięto {obecny - nowy} ({obecny}/3 → {etykieta})"


async def nadaj_pochwaly_pracownikowi(
    guild: discord.Guild,
    pracownik: discord.Member,
    nadajacy: discord.Member,
    ilosc: int = 1,
) -> tuple[bool, int, str, int, int, int, str]:
  ilosc = max(1, int(ilosc))
  user_role_ids = {r.id for r in pracownik.roles}
  obecny_poziom = sprawdz_obecny_poziom_pochwaly(pracownik)
  obecna_etykieta = f"{obecny_poziom}/2"

  if obecny_poziom >= 2:
    return (
        False,
        2,
        "2/2",
        0,
        0,
        sprawdz_obecny_poziom_plusa(pracownik),
        "Pracownik posiada już maksymalny poziom pochwał 2/2",
    )

  nowy_poziom = min(2, obecny_poziom + ilosc)
  faktycznie_dodano = nowy_poziom - obecny_poziom
  nowa_etykieta, nowa_rola_id = next(
      (etykieta, rid)
      for p, etykieta, rid in ROLE_POCHWAL
      if p == nowy_poziom
  )
  nowa_rola = guild.get_role(nowa_rola_id)
  if not nowa_rola:
    return (
        False,
        obecny_poziom,
        obecna_etykieta,
        0,
        0,
        sprawdz_obecny_poziom_plusa(pracownik),
        f"Brak roli dla pochwały {nowa_etykieta}",
    )

  role_do_zdjecia: list[discord.Role] = []
  for poziom, _, role_id in ROLE_POCHWAL:
    if poziom != nowy_poziom and role_id in user_role_ids:
      rola = guild.get_role(role_id)
      if rola:
        role_do_zdjecia.append(rola)

  try:
    if role_do_zdjecia:
      await pracownik.remove_roles(
          *role_do_zdjecia,
          reason=(
              f"Zmiana pochwały na {nowa_etykieta} (+{faktycznie_dodano})"
              f" przez {nadajacy.display_name}"
          ),
      )
    if nowa_rola not in pracownik.roles:
      await pracownik.add_roles(
          nowa_rola,
          reason=(
              f"Nadanie +{faktycznie_dodano} pochwał ({nowa_etykieta}) przez"
              f" {nadajacy.display_name}"
          ),
      )
  except discord.Forbidden:
    return (
        False,
        obecny_poziom,
        obecna_etykieta,
        0,
        0,
        sprawdz_obecny_poziom_plusa(pracownik),
        "Brak uprawnień bota do zmiany ról pochwał",
    )

  plusy_dodane = 0
  stan_plusow = sprawdz_obecny_poziom_plusa(pracownik)
  info_plusa = ""
  if nowy_poziom == 2:
    dodano_plusa, stan_plusow, _, info_plusa = await nadaj_plusy_pracownikowi(
        guild, pracownik, nadajacy, ilosc=1
    )
    if dodano_plusa:
      plusy_dodane = 1

  return (
      True,
      nowy_poziom,
      nowa_etykieta,
      faktycznie_dodano,
      plusy_dodane,
      stan_plusow,
      info_plusa,
  )


# ==============================================================================
# 4. PRZYCISKI POD PLUSAMI OD INŻ. ORAZ POD MINUSAMI (TYLKO ZARZĄD LSC)
# ==============================================================================
class PotwierdzPlusInzView(discord.ui.View):

  def __init__(
      self, target_ids: list[int] | None = None, ilosc_plusow: int = 1
  ):
    super().__init__(timeout=None)
    self.target_ids = target_ids or []
    self.ilosc_plusow = max(1, int(ilosc_plusow))

  def _wyciagnij_target_ids(self, message: discord.Message | None) -> list[int]:
    if self.target_ids:
      return self.target_ids
    if not message or not message.embeds:
      return []
    opis = message.embeds[0].description or ""
    sekcja_pracownikow = opis.split("📋 **DODATKOWE INFORMACJE**")[0]
    ids: list[int] = []
    for raw_id in re.findall(r"<@!?(\d{15,22})>", sekcja_pracownikow):
      uid = int(raw_id)
      if uid not in ids:
        ids.append(uid)
    return ids

  def _wyciagnij_ilosc_plusow(self, message: discord.Message | None) -> int:
    if message and message.embeds:
      opis = message.embeds[0].description or ""
      m = re.search(
          r"(?:Wnioskowane Plusy|Plusy / osoba):\s*`(\d+)`", opis
      )
      if m:
        return max(1, int(m.group(1)))
    return max(1, int(self.ilosc_plusow))

  @discord.ui.button(
      label="Zatwierdź plusa",
      style=discord.ButtonStyle.success,
      custom_id="lsc_potwierdz_plus_inz_btn",
      emoji="✅",
  )
  async def zatwierdz_plus_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może zatwierdzać plusy wypisane przez Inż.",
          ephemeral=True,
      )
      return
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
      return

    ids = self._wyciagnij_target_ids(interaction.message)
    if not ids:
      await interaction.response.send_message(
          "❌ Nie znaleziono pracowników w tej wiadomości.", ephemeral=True
      )
      return

    ilosc_do_przyznania = self._wyciagnij_ilosc_plusow(interaction.message)
    wyniki_log: list[str] = []
    nadano_osob = 0
    limit_osob = 0
    inne_osob = 0

    for uid in ids:
      member = interaction.guild.get_member(uid)
      if not member:
        try:
          member = await interaction.guild.fetch_member(uid)
        except discord.NotFound:
          member = None
      if not member:
        inne_osob += 1
        wyniki_log.append(f"❓ · ID `{uid}` — brak na serwerze")
        continue

      poprzedni_stan = sprawdz_obecny_poziom_plusa(member)
      ok, stan, dodano_faktycznie, status = await nadaj_plusy_pracownikowi(
          interaction.guild,
          member,
          interaction.user,
          ilosc=ilosc_do_przyznania,
      )
      if ok:
        nadano_osob += 1
        dopisek_max = " (**osiągnięto limit 20/20!**)" if stan >= 20 else ""
        wyniki_log.append(
            f"✅ · {format_ping_i_nick(member)} (+`{dodano_faktycznie}`):"
            f" `{poprzedni_stan}/20` → **`{stan}/20`**{dopisek_max}"
        )
      elif stan >= 20:
        limit_osob += 1
        wyniki_log.append(
            f"⭐ · {format_ping_i_nick(member)} — **już limit `20/20`**"
            " (pominięto)"
        )
      else:
        inne_osob += 1
        wyniki_log.append(
            f"⚠️ · {format_ping_i_nick(member)} — {status} (`{stan}/20`)"
        )

    for child in self.children:
      if isinstance(child, discord.ui.Button):
        child.disabled = True
    button.label = f"Zatwierdzono ({interaction.user.display_name[:16]})"

    if interaction.message and interaction.message.embeds:
      embed = interaction.message.embeds[0].copy()
      embed.color = KOLOR_LSC_ZIELONY
      if embed.title:
        embed.title = embed.title.replace(" (DO ZATWIERDZENIA)", "")
      opis = embed.description or ""
      opis = opis.replace(
          "⏳ · **Status:** **Oczekuje na zatwierdzenie Zarządu**\n", ""
      )
      podsumowanie_licznikow = (
          f"📊 · **Podsumowanie:** przyznano **`{nadano_osob}`** os."
          f" (po `+{ilosc_do_przyznania}`), limit `20/20`: **`{limit_osob}`**"
          + (f", inne/brak: **`{inne_osob}`**" if inne_osob else "")
      )
      status_blok = (
          f"✅ · **Zatwierdził:** {format_tylko_ping(interaction.user)}\n"
          f"{podsumowanie_licznikow}"
      )
      stopka_max = f"\n{LINIA_SZEROKA}\n{MAX_SZEROKOSC_SPACER}"
      if stopka_max in opis:
        opis = opis.replace(stopka_max, f"\n{status_blok}{stopka_max}")
      else:
        opis = f"{opis}\n{status_blok}"
      embed.description = opis
      wymus_max_szerokosc_embeda(embed)
      await interaction.message.edit(embed=embed, view=self)
    elif interaction.message:
      await interaction.message.edit(view=self)

    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "zatwierdz_plus_inz",
        f"Zatwierdzono plusy od Inż. (ilość: +{ilosc_do_przyznania}): "
        + "; ".join(wyniki_log),
    )
    await interaction.response.send_message(
        "✅ Zatwierdzono plusy:\n" + "\n".join(wyniki_log),
        ephemeral=True,
    )

  @discord.ui.button(
      label="Odrzuć",
      style=discord.ButtonStyle.danger,
      custom_id="lsc_odrzuc_plus_inz_btn",
      emoji="✖️",
  )
  async def odrzuc_plus_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może odrzucać plusy wypisane przez Inż.",
          ephemeral=True,
      )
      return
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
      return

    for child in self.children:
      if isinstance(child, discord.ui.Button):
        child.disabled = True
    button.label = f"Odrzucono ({interaction.user.display_name[:16]})"

    if interaction.message and interaction.message.embeds:
      embed = interaction.message.embeds[0].copy()
      embed.color = KOLOR_LSC_CZERWONY
      if embed.title:
        embed.title = embed.title.replace(
            " (DO ZATWIERDZENIA)", " (ODRZUCONO)"
        )
      opis = embed.description or ""
      opis = opis.replace(
          "⏳ · **Status:** **Oczekuje na zatwierdzenie Zarządu**\n", ""
      )
      status_blok = (
          f"❌ · **Odrzucił:** {format_tylko_ping(interaction.user)}"
      )
      stopka_max = f"\n{LINIA_SZEROKA}\n{MAX_SZEROKOSC_SPACER}"
      if stopka_max in opis:
        opis = opis.replace(stopka_max, f"\n{status_blok}{stopka_max}")
      else:
        opis = f"{opis}\n{status_blok}"
      embed.description = opis
      wymus_max_szerokosc_embeda(embed)
      await interaction.message.edit(embed=embed, view=self)
    elif interaction.message:
      await interaction.message.edit(view=self)

    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "odrzuc_plus_inz",
        "Odrzucono wniosek o plusa od Inż.",
    )
    await interaction.response.send_message(
        "❌ Odrzucono wniosek o plusa (role nie zostały nadane).",
        ephemeral=True,
    )


class CofnijMinusModal(discord.ui.Modal, title="Cofnięcie minusa — LSC"):
  ile = discord.ui.TextInput(
      label="Ile minusów usunąć? (1, 2 lub 3)",
      default="1",
      max_length=1,
  )
  powod_cofniecia = discord.ui.TextInput(
      label="Powód cofnięcia minusa",
      required=False,
      default="Cofnięcie minusa",
      max_length=250,
  )

  def __init__(
      self,
      view_ref: "CofnijMinusView",
      button_ref: discord.ui.Button,
      message_ref: discord.Message | None,
      target_ids: list[int],
  ):
    super().__init__()
    self.view_ref = view_ref
    self.button_ref = button_ref
    self.message_ref = message_ref
    self.target_ids = target_ids

  async def on_submit(self, interaction: discord.Interaction):
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
      return
    wpisane = self.ile.value.strip()
    if wpisane not in ("1", "2", "3"):
      await interaction.response.send_message(
          "❌ Wpisz liczbę **1, 2 lub 3**.", ephemeral=True
      )
      return
    await interaction.response.defer(ephemeral=True, thinking=True)

    powod = czysta_wartosc_kodu(self.powod_cofniecia.value or "Cofnięcie minusa")
    wyniki: list[str] = []
    zostaly = False
    for uid in self.target_ids:
      member = interaction.guild.get_member(uid)
      if not member:
        wyniki.append(f"• ID `{uid}` — brak na serwerze")
        continue
      ok, nowy, _, status = await cofnij_minus_pracownikowi(
          interaction.guild, member, interaction.user, ilosc=int(wpisane)
      )
      zostaly = zostaly or nowy > 0
      wyniki.append(f"• {format_ping_i_nick(member)} — {status}")

    # Przycisk znika dopiero, gdy nikomu nie zostały minusy
    if not zostaly:
      self.button_ref.disabled = True
      self.button_ref.label = f"Cofnięto ({interaction.user.display_name[:16]})"
    if self.message_ref and self.message_ref.embeds:
      embed = self.message_ref.embeds[0].copy()
      opis = embed.description or ""
      dopisek = (
          f"\n↩️ · **Cofnięto {wpisane}:** {interaction.user.mention}"
          f" | *{powod}*"
      )
      stopka = f"\n{LINIA_SZEROKA}\n{MAX_SZEROKOSC_SPACER}"
      opis = (
          opis.replace(stopka, dopisek + stopka)
          if stopka in opis
          else opis + dopisek
      )
      embed.description = opis[:4096]
      try:
        await self.message_ref.edit(embed=embed, view=self.view_ref)
      except discord.HTTPException:
        pass
    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "przycisk: cofnij_minus",
        f"Powód: `{powod}` | " + " | ".join(wyniki),
    )
    await interaction.followup.send("\n".join(wyniki), ephemeral=True)


class CofnijMinusView(discord.ui.View):

  def __init__(self, target_ids: list[int] | None = None):
    super().__init__(timeout=None)
    self.target_ids = target_ids or []

  @discord.ui.button(
      label="Cofnij minus",
      style=discord.ButtonStyle.secondary,
      custom_id="lsc_cofnij_minus_btn",
      emoji="↩️",
  )
  async def cofnij_minus_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może użyć przycisku **Cofnij minus**.",
          ephemeral=True,
      )
      return
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
      return

    ids_do_cofniecia = list(self.target_ids)
    if (
        not ids_do_cofniecia
        and interaction.message
        and interaction.message.embeds
    ):
      tekst_embeda = interaction.message.embeds[0].description or ""
      sekcja_pracownikow = tekst_embeda.split("📋 **DODATKOWE INFORMACJE**")[0]
      for raw_id in re.findall(r"<@!?(\d{15,22})>", sekcja_pracownikow):
        uid = int(raw_id)
        if uid not in ids_do_cofniecia:
          ids_do_cofniecia.append(uid)

    if not ids_do_cofniecia:
      await interaction.response.send_message(
          "❌ Nie znaleziono pracowników powiązanych z tą wiadomością.",
          ephemeral=True,
      )
      return

    await interaction.response.send_modal(
        CofnijMinusModal(
            view_ref=self,
            button_ref=button,
            message_ref=interaction.message,
            target_ids=ids_do_cofniecia,
        )
    )


# ==============================================================================
# 5. SYSTEM TICKETÓW W KATEGORII 1104250599878430790
# ==============================================================================
def normalizuj_nazwe_ticketu(nazwa: str) -> str:
  return re.sub(r"[^a-z0-9\-_]+", "-", nazwa.lower()).strip("-")[:95]


def zbuduj_nazwe_ticketu_odznaki(numer: str, imie_nazwisko: str) -> str:
  numer_czysty = re.sub(r"[^0-9A-Za-z]+", "", numer).strip()
  bez_znakow = unicodedata.normalize("NFKD", imie_nazwisko.strip())
  bez_diakrytykow = "".join(
      ch for ch in bez_znakow if not unicodedata.combining(ch)
  )
  slowa = [
      re.sub(r"[^A-Za-z0-9]+", "", tok).lower()
      for tok in re.split(r"[\s\-_]+", bez_diakrytykow)
  ]
  czesc_osoby = "-".join(s for s in slowa if s)

  if numer_czysty and czesc_osoby:
    nazwa = f"{numer_czysty}-{czesc_osoby}"
  elif numer_czysty:
    nazwa = numer_czysty
  else:
    nazwa = czesc_osoby or "ticket"
  return nazwa[:95]


def zbuduj_nick_pracownika(numer: str | None, imie_nazwisko: str) -> str:
  czyste_imie = re.sub(r"\s+", " ", imie_nazwisko.strip())
  if numer:
    nr = str(numer).strip().strip("[]")
    return f"[{nr}] {czyste_imie}"[:32]
  return czyste_imie[:32]


def _wyciagnij_id_z_tekstu(tekst: str | None) -> int | None:
  if not tekst:
    return None
  match = re.search(r"Autor\s*ID:\s*(\d{15,22})", tekst)
  if match:
    return int(match.group(1))
  match_ping = re.search(r"<@!?(\d{15,22})>", tekst)
  if match_ping:
    return int(match_ping.group(1))
  return None


def _wyciagnij_ic_z_ticketu(
    channel: discord.TextChannel | discord.Thread,
    message: discord.Message | None,
    target: discord.Member | None,
) -> str:
  """Pobiera Imię i nazwisko IC z tematu kanału, embeda panelu lub nicku pracownika."""
  if isinstance(channel, discord.TextChannel) and channel.topic:
    m = re.search(r"\|\s*IC:\s*(.+)$", channel.topic.strip())
    if m and m.group(1).strip():
      return re.sub(r"\s+", " ", m.group(1).strip())

  if message:
    for emb in message.embeds:
      for field in emb.fields:
        if "imię i nazwisko" in (field.name or "").lower():
          czyste = (field.value or "").replace("`", "").strip()
          if czyste:
            return re.sub(r"\s+", " ", czyste)

  if target:
    czysty_nick = re.sub(r"^\[[^\]]+\]\s*", "", target.display_name).strip()
    if czysty_nick:
      return re.sub(r"\s+", " ", czysty_nick)

  bez_prefiksu = re.sub(
      r"^(?:raport|skarga|zarzad|odwolanie-minus|\d+)\s*[-–—]\s*",
      "",
      channel.name,
      flags=re.I,
  )
  slowa = [s.capitalize() for s in bez_prefiksu.split("-") if s]
  return " ".join(slowa) if slowa else "Pracownik"


async def znajdz_autora_ticketu(
    channel: discord.TextChannel | discord.Thread,
    message: discord.Message | None,
) -> discord.Member | None:
  guild = channel.guild

  if isinstance(channel, discord.TextChannel) and channel.topic:
    uid = _wyciagnij_id_z_tekstu(channel.topic)
    if uid:
      member = guild.get_member(uid)
      if not member:
        try:
          member = await guild.fetch_member(uid)
        except discord.NotFound:
          member = None
      if member and not member.bot:
        return member

  if message:
    zrodla_panelu = [message.content or ""]
    for emb in message.embeds:
      if emb.footer and emb.footer.text:
        zrodla_panelu.append(emb.footer.text)
      if emb.description:
        zrodla_panelu.append(emb.description)
    for zrodlo in zrodla_panelu:
      uid = _wyciagnij_id_z_tekstu(zrodlo)
      if uid:
        member = guild.get_member(uid)
        if not member:
          try:
            member = await guild.fetch_member(uid)
          except discord.NotFound:
            member = None
        if member and not member.bot:
          return member

  if isinstance(channel, discord.Thread) and channel.owner:
    if isinstance(channel.owner, discord.Member) and not channel.owner.bot:
      return channel.owner

  if isinstance(channel, discord.TextChannel):
    for target, overwrite in channel.overwrites.items():
      if isinstance(target, discord.Member) and not target.bot:
        if overwrite.view_channel and not czy_zarzad(target):
          return target

  try:
    async for hist_msg in channel.history(limit=5, oldest_first=True):
      if hist_msg.content:
        members = wyodrebnij_wielu_czlonkow(hist_msg.content, guild)
        for m in members:
          if not m.bot and not czy_zarzad(m):
            return m
        if members and not members[0].bot:
          return members[0]
      if isinstance(hist_msg.author, discord.Member) and not hist_msg.author.bot:
        if not czy_zarzad(hist_msg.author):
          return hist_msg.author
  except Exception:
    pass

  return None


async def znajdz_ticket_pracownika(
    guild: discord.Guild,
    pracownik: discord.Member | None,
    osoba_tekst: str,
) -> discord.TextChannel | None:
  if pracownik:
    for ch in guild.text_channels:
      if ch.topic and _wyciagnij_id_z_tekstu(ch.topic) == pracownik.id:
        return ch
    for ch in guild.text_channels:
      overwrite = ch.overwrites.get(pracownik)
      if overwrite and overwrite.view_channel and not czy_zarzad(pracownik):
        return ch

  tokeny = [
      re.sub(r"[^a-z0-9]+", "", tok)
      for tok in _normalizuj_nazwe(osoba_tekst).split()
      if len(tok) >= 2
  ]
  if not tokeny:
    return None

  najlepszy_ch: discord.TextChannel | None = None
  najlepszy_wynik = 0
  for ch in guild.text_channels:
    nazwa_norm = re.sub(r"[^a-z0-9]+", "", ch.name.lower())
    trafienia = sum(1 for t in tokeny if t in nazwa_norm)
    if trafienia > najlepszy_wynik:
      najlepszy_wynik = trafienia
      najlepszy_ch = ch

  if najlepszy_ch and najlepszy_wynik >= max(1, len(tokeny) - 1):
    return najlepszy_ch
  return None


BLOKADY_JOB: set[int] = set()


class NadajJobOdznakaModal(
    discord.ui.Modal, title="Nadanie JOB i Odznaki — LSC"
):
  numer_odznaki = discord.ui.TextInput(
      label="Numer odznaki od 149 do 200",
      placeholder="np. 150",
      required=True,
      max_length=5,
  )

  def __init__(self, panel_message: discord.Message | None = None):
    super().__init__()
    self.panel_message = panel_message

  async def on_submit(self, interaction: discord.Interaction):
    kanal = interaction.channel
    if not czy_zarzad(interaction.user) or not interaction.guild or not kanal:
      await interaction.response.send_message("❌ Brak uprawnień.", ephemeral=True)
      return
    # Odpowiadamy od razu: Discord daje tylko 3 sekundy
    await interaction.response.defer(ephemeral=True, thinking=True)
    if kanal.id in BLOKADY_JOB:
      await interaction.followup.send("⏳ Job jest już nadawany.", ephemeral=True)
      return
    BLOKADY_JOB.add(kanal.id)
    try:
      await interaction.followup.send(await self._nadaj(interaction), ephemeral=True)
    except Exception as e:
      print(f"Błąd nadaj job: {e!r}")
      await interaction.followup.send(
          "❌ Coś poszło nie tak. Sprawdź role i listę odznak przed ponowną próbą.",
          ephemeral=True,
      )
    finally:
      BLOKADY_JOB.discard(kanal.id)

  async def _nadaj(self, interaction: discord.Interaction) -> str:
    odznaka = self.numer_odznaki.value.strip().strip("[]")
    if not odznaka.isdigit() or not 149 <= int(odznaka) <= 200:
      return "❌ Numer musi być z zakresu **149–200**."
    stan = await wczytaj_stan_odznak_async()
    if _znajdz_wpis_po_numerze(stan["wpisy"], odznaka)[0]:
      return f"⚠️ Odznaka `{odznaka}` jest już zajęta."

    msg = self.panel_message or interaction.message
    target = await znajdz_autora_ticketu(interaction.channel, msg)
    if not target:
      return "❌ Nie znaleziono pracownika na tym tickecie."
    osoba = _wyciagnij_ic_z_ticketu(interaction.channel, msg, target)
    uwagi = []
    role = [r for rid in ROLE_JOB_RAPORT if (r := interaction.guild.get_role(rid))]
    try:
      await target.add_roles(*role, reason=f"Nadanie JOB (odznaka {odznaka})")
    except discord.Forbidden:
      uwagi.append("brak uprawnień do ról")
    try:
      await target.edit(nick=zbuduj_nick_pracownika(odznaka, osoba))
    except discord.Forbidden:
      uwagi.append("brak uprawnień do zmiany nicku")

    _, komunikat, _ = await dodaj_odznake_do_listy(
        guild=interaction.guild,
        zarzadzajacy=interaction.user,
        numer_czysty=odznaka,
        osoba_czysty=osoba,
        zrodlo_komendy="nadaj_job -> nadajodznake",
        wskazany_czlonek=target,
    )

    embed = discord.Embed(
        description=(
            f"# 🪪 ODZNAKA [{odznaka}]\n"
            f"## {czysta_wartosc_kodu(osoba)}\n"
            f"{LINIA_SZEROKA}\n"
            "### 📍  Zapraszamy teraz po odbiór JOBA IC\n"
            f"{target.mention}, zgłoś się **w grze** do kogoś z Zarządu LSC.\n"
            f"{LINIA_SZEROKA}\n"
            "**📋 Wzór raportu służby**\n"
            "```text\nData:\nGodzina rozpoczęcia służby:\n"
            "Godzina zakończenia służby:\nSuma:\nSuma tygodniowa:\n```\n"
            "⚡ Wpisz **`!tazer`**, aby wymienić **2 plusy** na **TAZER**"
            " (od rangi **Mechanik**)."
        ),
        color=KOLOR_LSC_ZIELONY,
        timestamp=datetime.now(timezone.utc),
    )
    embed.add_field(name="👑  Nadał", value=interaction.user.mention, inline=True)
    embed.set_footer(text="© 2026 Los Santos Customs  •  Przydział JOB")
    await interaction.channel.send(
        content=target.mention,
        embed=embed,
        allowed_mentions=discord.AllowedMentions(users=True, roles=False, everyone=False),
    )
    try:
      await interaction.channel.edit(name=zbuduj_nazwe_ticketu_odznaki(odznaka, osoba))
    except discord.HTTPException:
      uwagi.append("nie zmieniono nazwy ticketu")
    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "nadaj_job",
        f"Pracownik: {target.mention} | Odznaka: `[{odznaka}]`",
    )
    dopisek = f"\n⚠️ {', '.join(uwagi)}" if uwagi else ""
    return f"✅ Job nadany.\n{komunikat}{dopisek}"


class ZmienNazweTicketuModal(discord.ui.Modal, title="Zmiana nazwy ticketu"):
  nowa_nazwa = discord.ui.TextInput(
      label="Nowa nazwa kanału / ticketu",
      placeholder="np. 162-xavier-malibu",
      required=True,
      max_length=80,
  )

  async def on_submit(self, interaction: discord.Interaction):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może zmienić nazwę ticketu.", ephemeral=True
      )
      return
    if not isinstance(interaction.channel, (discord.TextChannel, discord.Thread)):
      await interaction.response.send_message(
          "❌ Ta akcja działa tylko na kanale lub wątku ticketu.", ephemeral=True
      )
      return

    czysta = normalizuj_nazwe_ticketu(self.nowa_nazwa.value)
    if not czysta:
      await interaction.response.send_message(
          "❌ Podaj poprawną nazwę.", ephemeral=True
      )
      return

    await interaction.channel.edit(name=czysta)
    asyncio.create_task(log_ticketu(interaction.guild, interaction.user, interaction.channel, "Zmieniono nazwę"))
    await interaction.response.send_message(
        f"✅ Zmieniono nazwę ticketu na **`{czysta}`**.", ephemeral=True
    )


class DodajOsobeTicketModal(discord.ui.Modal, title="Dodaj osobę do ticketu"):
  osoba_input = discord.ui.TextInput(
      label="Osoba (ping lub ID użytkownika)",
      placeholder="np. @JanKowalski lub 123456789012345678",
      required=True,
      max_length=120,
  )

  async def on_submit(self, interaction: discord.Interaction):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może dodawać osoby do ticketu.",
          ephemeral=True,
      )
      return
    if not interaction.guild or not isinstance(
        interaction.channel, (discord.TextChannel, discord.Thread)
    ):
      await interaction.response.send_message(
          "❌ Ta akcja działa tylko na serwerze.", ephemeral=True
      )
      return

    members = wyodrebnij_wielu_czlonkow(self.osoba_input.value, interaction.guild)
    if not members:
      await interaction.response.send_message(
          "❌ Nie znaleziono użytkownika na serwerze (podaj ping lub ID).",
          ephemeral=True,
      )
      return

    target = members[0]
    if isinstance(interaction.channel, discord.Thread):
      await interaction.channel.add_user(target)
    else:
      await interaction.channel.set_permissions(
          target,
          view_channel=True,
          send_messages=True,
          read_message_history=True,
          attach_files=True,
      )
    asyncio.create_task(log_ticketu(interaction.guild, interaction.user, interaction.channel, "Dodano osobę"))
    await interaction.response.send_message(
        f"✅ Dodano {target.mention} do ticketu.", ephemeral=True
    )


class UsunOsobeTicketModal(discord.ui.Modal, title="Usuń osobę z ticketu"):
  osoba_input = discord.ui.TextInput(
      label="Osoba (ping lub ID użytkownika)",
      placeholder="np. @JanKowalski lub 123456789012345678",
      required=True,
      max_length=120,
  )

  async def on_submit(self, interaction: discord.Interaction):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może usuwać osoby z ticketu.",
          ephemeral=True,
      )
      return
    if not interaction.guild or not isinstance(
        interaction.channel, (discord.TextChannel, discord.Thread)
    ):
      await interaction.response.send_message(
          "❌ Ta akcja działa tylko na serwerze.", ephemeral=True
      )
      return

    members = wyodrebnij_wielu_czlonkow(self.osoba_input.value, interaction.guild)
    if not members:
      await interaction.response.send_message(
          "❌ Nie znaleziono użytkownika na serwerze (podaj ping lub ID).",
          ephemeral=True,
      )
      return

    target = members[0]
    if isinstance(interaction.channel, discord.Thread):
      await interaction.channel.remove_user(target)
    else:
      await interaction.channel.set_permissions(target, overwrite=None)
    asyncio.create_task(log_ticketu(interaction.guild, interaction.user, interaction.channel, "Usunięto osobę"))
    await interaction.response.send_message(
        f"🔒 Usunięto {target.mention} z ticketu.", ephemeral=True
    )


class RaportDaneIcModal(
    discord.ui.Modal, title="Otwieranie Ticketu Raport — LSC"
):
  imie_nazwisko_ic = discord.ui.TextInput(
      label="Imię i nazwisko IC",
      placeholder="np. Jan Kowal",
      required=True,
      max_length=80,
  )

  async def on_submit(self, interaction: discord.Interaction):
    imie_ic = self.imie_nazwisko_ic.value.strip()
    if not imie_ic:
      await interaction.response.send_message(
          "❌ Wpisz poprawne **Imię i nazwisko IC**.", ephemeral=True
      )
      return
    await utworz_ticket_lsc(
        interaction, kategoria_key="raport", imie_nazwisko_ic=imie_ic
    )


class OdliczanieZamknieciaView(discord.ui.View):

  def __init__(self, channel_id: int):
    super().__init__(timeout=15)
    self.channel_id = channel_id
    self.anulowano = False

  @discord.ui.button(
      label="Anuluj zamykanie",
      style=discord.ButtonStyle.secondary,
      emoji="🛑",
  )
  async def anuluj_odliczanie(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może anulować zamykanie ticketu.",
          ephemeral=True,
      )
      return

    self.anulowano = True
    task = AKTYWNE_ZAMYKANIE_TICKETOW.pop(self.channel_id, None)
    if task and not task.done():
      task.cancel()

    button.disabled = True
    button.label = "Zamykanie anulowane"
    await interaction.response.edit_message(
        content=(
            f"🛑 {interaction.user.mention} **anulował zamykanie ticketu**."
            " Ticket pozostaje otwarty."
        ),
        view=self,
    )


async def uruchom_odliczanie_zamkniecia(
    channel: discord.TextChannel | discord.Thread,
    zarzadzajacy: discord.Member,
    guild: discord.Guild | None,
):
  widok = OdliczanieZamknieciaView(channel.id)
  msg = await channel.send(
      content=(
          f"🔒 {zarzadzajacy.mention} potwierdził zamknięcie — **ticket"
          " zostanie zamknięty za 5 sekund.** Kliknij przycisk poniżej, aby"
          " anulować."
      ),
      view=widok,
  )

  async def _zadanie():
    try:
      await asyncio.sleep(5)
      if widok.anulowano:
        return
      await wyslij_log_komendy(
          guild,
          zarzadzajacy,
          "close",
          f"Zamknięto i usunięto ticket `#{channel.name}`",
      )
      await usun_ticket(channel, zarzadzajacy, 
          reason=f"Ticket zamknięty przez {zarzadzajacy.display_name}"
      )
    except asyncio.CancelledError:
      pass
    except discord.Forbidden:
      try:
        await msg.edit(
            content="❌ Bot nie ma uprawnień do usunięcia tego kanału.",
            view=None,
        )
      except Exception:
        pass
    finally:
      AKTYWNE_ZAMYKANIE_TICKETOW.pop(channel.id, None)

  poprzednie = AKTYWNE_ZAMYKANIE_TICKETOW.pop(channel.id, None)
  if poprzednie and not poprzednie.done():
    poprzednie.cancel()
  AKTYWNE_ZAMYKANIE_TICKETOW[channel.id] = asyncio.create_task(_zadanie())


class DrugiePotwierdzenieZamknieciaView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=60)

  @discord.ui.button(
      label="Tak, usuń ticket (2/2)",
      style=discord.ButtonStyle.danger,
      emoji="🗑️",
  )
  async def potwierdz_2(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może zamknąć ticket.", ephemeral=True
      )
      return
    if not isinstance(
        interaction.channel, (discord.TextChannel, discord.Thread)
    ) or not isinstance(interaction.user, discord.Member):
      return

    if interaction.channel.id in AKTYWNE_ZAMYKANIE_TICKETOW:
      await interaction.response.edit_message(
          content="⏳ Zamykanie tego ticketu jest już w toku.", view=None
      )
      return

    for child in self.children:
      if isinstance(child, discord.ui.Button):
        child.disabled = True

    await interaction.response.edit_message(
        content=(
            "✅ Potwierdzono dwukrotnie (2/2). Rozpoczęto 5s odliczanie na"
            " kanale."
        ),
        view=self,
    )
    await uruchom_odliczanie_zamkniecia(
        interaction.channel, interaction.user, interaction.guild
    )

  @discord.ui.button(
      label="Anuluj",
      style=discord.ButtonStyle.secondary,
      emoji="✖️",
  )
  async def anuluj_2(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    for child in self.children:
      if isinstance(child, discord.ui.Button):
        child.disabled = True
    await interaction.response.edit_message(
        content="👌 Anulowano zamykanie ticketu.", view=self
    )


class PierwszePotwierdzenieZamknieciaView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=60)

  @discord.ui.button(
      label="Potwierdź (1/2)",
      style=discord.ButtonStyle.danger,
      emoji="⚠️",
  )
  async def potwierdz_1(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może zamknąć ticket.", ephemeral=True
      )
      return
    await interaction.response.edit_message(
        content=(
            "🚨 **Drugie potwierdzenie (2/2):** Czy na pewno chcesz trwale"
            " usunąć ten ticket?"
        ),
        view=DrugiePotwierdzenieZamknieciaView(),
    )

  @discord.ui.button(
      label="Anuluj",
      style=discord.ButtonStyle.secondary,
      emoji="✖️",
  )
  async def anuluj_1(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    for child in self.children:
      if isinstance(child, discord.ui.Button):
        child.disabled = True
    await interaction.response.edit_message(
        content="👌 Anulowano zamykanie ticketu.", view=self
    )


class PanelRaportuTicketuView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Przejmij (Claim)",
      style=discord.ButtonStyle.primary,
      custom_id="lsc_tt_raport_claim",
      emoji="🙋‍♂️",
  )
  async def claim_raport(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await przejmij_ticket(self, interaction, button)

  @discord.ui.button(
      label="Nadaj job",
      style=discord.ButtonStyle.success,
      custom_id="lsc_tt_raport_nadaj_job",
      emoji="🪪",
  )
  async def nadaj_job_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może nadać job.", ephemeral=True
      )
      return
    await interaction.response.send_modal(
        NadajJobOdznakaModal(panel_message=interaction.message)
    )

  @discord.ui.button(
      label="Nazwa",
      style=discord.ButtonStyle.secondary,
      custom_id="lsc_tt_raport_rename",
      emoji="✏️",
  )
  async def nazwa_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(ZmienNazweTicketuModal())


class PanelAkcjiTicketuView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Przejmij (Claim)",
      style=discord.ButtonStyle.primary,
      custom_id="lsc_tt_claim",
      emoji="🙋‍♂️",
  )
  async def claim(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await przejmij_ticket(self, interaction, button)

  @discord.ui.button(
      label="Dodaj",
      style=discord.ButtonStyle.secondary,
      custom_id="lsc_tt_add",
      emoji="➕",
  )
  async def dodaj_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(DodajOsobeTicketModal())

  @discord.ui.button(
      label="Usuń",
      style=discord.ButtonStyle.secondary,
      custom_id="lsc_tt_remove",
      emoji="➖",
  )
  async def usun_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(UsunOsobeTicketModal())

  @discord.ui.button(
      label="Nazwa",
      style=discord.ButtonStyle.secondary,
      custom_id="lsc_tt_rename",
      emoji="✏️",
  )
  async def nazwa_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(ZmienNazweTicketuModal())

  @discord.ui.button(
      label="Zamknij",
      style=discord.ButtonStyle.danger,
      custom_id="lsc_tt_close",
      emoji="🔒",
  )
  async def zamknij_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może zamknąć ticket.", ephemeral=True
      )
      return
    await interaction.response.send_message(
        "⚠️ **Pierwsze potwierdzenie (1/2):** Czy chcesz zamknąć ten ticket?",
        view=PierwszePotwierdzenieZamknieciaView(),
        ephemeral=True,
    )


# TICKETY-LSC-START
# klucz: (prefiks kanału, nazwa, emoji, kolor)
KATEGORIE_SPRAW = {
    "kontakt_zarzad": ("zarzad", "Kontakt Zarząd", "👑", "#F1C40F"),
    "skarga": ("skarga", "Skarga", "⚖️", "#E74C3C"),
    "odwolanie_minus": ("odwolanie-minus", "Odwołanie od minusa", "🔻", "#9B59B6"),
}

WZORY_TICKETOW = {
    "kontakt_zarzad": """Imię i Nazwisko (PING):

Kategoria sprawy:

Opis sprawy:

Załączniki:""",
    "skarga": """Twoje Imię i Nazwisko (PING):

Kogo dotyczy skarga (odznaka / Imię i Nazwisko IC):

Data i godzina zdarzenia:

Rodzaj przewinienia:

Opis sytuacji:

Dowody (SS / klip / bodycam):""",
    "odwolanie_minus": """Imię i Nazwisko (PING):

Data nadania minusa:

Kto nadał karę (PING):

Powód nadania minusa:

Twoje uzasadnienie:

Dowody (SS / klip):""",
}

WSKAZOWKI_TICKETOW = {
    "kontakt_zarzad": (
        "**Kategoria:** urlop, awans, współpraca lub inne",
        "**Opis:** krótko i konkretnie, z czym przychodzisz",
        "**Załączniki:** opcjonalnie",
    ),
    "skarga": (
        "**Przewinienie:** np. brak kultury, zła wycena tuningu, łamanie regulaminu",
        "**Opis:** przebieg zdarzenia na warsztacie lub poza nim",
        "**Dowody:** wymagane, wklej linki lub załącz pliki",
    ),
    "odwolanie_minus": (
        "**Uzasadnienie:** dlaczego uważasz, że minus jest niesłuszny",
        "**Dowody:** opcjonalnie",
    ),
}


def zbuduj_opis_powitalny(guild: discord.Guild, imie_ic: str) -> str:
  emoji = discord.utils.get(guild.emojis, name="LSC")
  lsc = str(emoji) if emoji else "🔧"
  linia = "# ════════════════════════════\n"
  imie = re.sub(r"[`~\n]", "", imie_ic).strip() or "Imię Nazwisko"
  return (
      f"# {lsc} WITAMY W SZEREGACH {lsc}\n"
      "## 📸  WYMAGANE:\n"
      "### Wyślij tutaj Screen ZAAKCEPTOWANEGO PODANIA!\n"
      "> ⚠️ Bez screena nie otrzymasz JOBA.\n"
      + linia
      + "> Zapoznaj się szczegółowo z <#1104248010113818697> - wchodząc w"
      " szeregi LSC automatycznie go akceptujesz!\n"
      "> Przeczytaj jakie są <#1509856390276055160> i sprawdź jak poprawnie"
      " rozpocząć służbę na kanale <#1510734297143709896>\n"
      "> Przygotuj się do testu na kanale <#1170451221241401464>\n"
      + linia
      + "## WZÓR NA RAPORT\n"
      "```\nData:\nGodzina rozpoczęcia służby:\nGodzina zakończenia służby:\n"
      "Suma:\nSuma tygodniowa:\n```\n"
      + linia
      + "## PLAKIETKA\n"
      f"```\n/opis ~w~ LSC ~n~ ~HC_155~Praktykant ~n~~w~[~HC_118~XX~w~] {imie}\n```\n"
      + linia
      + "## Bez prawa jazdy kategorii B ani rusz… a już na pewno nie do pracy\n"
      + linia
      + f"{lsc} PO ODBIÓR JOBA ZAPRASZAMY IC DO KOGOŚ Z ZARZĄDU MASZ NA TO"
      f" 24H! {lsc}"
  )


async def utworz_ticket_lsc(
    interaction: discord.Interaction,
    kategoria_key: str,
    imie_nazwisko_ic: str | None = None,
):
  guild = interaction.guild
  if not guild or not isinstance(interaction.user, discord.Member):
    return
  await interaction.response.defer(ephemeral=True)
  category = guild.get_channel(KATEGORIA_TICKETY_ID)
  if not isinstance(category, discord.CategoryChannel):
    await interaction.followup.send("❌ Brak kategorii ticketów.", ephemeral=True)
    return

  if kategoria_key == "raport":
    prefiks = "raport"
    embed = discord.Embed(
        description=zbuduj_opis_powitalny(guild, imie_nazwisko_ic or ""),
        color=KOLOR_LSC_CZERWONY,
    )
    widok: discord.ui.View = PanelRaportuTicketuView()
    stopka = "© 2026 🔧 LSC 🔧 | OsloRP × System Ticketów"
  else:
    prefiks, nazwa, ikona, kolor = KATEGORIE_SPRAW[kategoria_key]
    embed = discord.Embed(
        title=f"{ikona}  {nazwa.upper()}",
        description=(
            f"Witaj {interaction.user.mention}! Twoje zgłoszenie zostało"
            " przyjęte.\n"
            f"{LINIA_SZEROKA}\n"
            "### 📝  Skopiuj, uzupełnij i wyślij\n"
            f"```text\n{WZORY_TICKETOW[kategoria_key]}\n```\n"
            "### 💡  Jak wypełnić\n"
            + "\n".join(f"▫️ {w}" for w in WSKAZOWKI_TICKETOW[kategoria_key])
        ),
        color=discord.Color.from_str(kolor),
    )
    widok = PanelAkcjiTicketuView()
    stopka = f"© 2026 LSC × {nazwa} | Autor ID: {interaction.user.id}"

  dostep = discord.PermissionOverwrite(
      view_channel=True,
      send_messages=True,
      read_message_history=True,
      attach_files=True,
  )
  overwrites = {
      guild.default_role: discord.PermissionOverwrite(view_channel=False),
      interaction.user: dostep,
      guild.me: discord.PermissionOverwrite(
          view_channel=True,
          send_messages=True,
          read_message_history=True,
          manage_channels=True,
          manage_permissions=True,
      ),
  }
  for role_id in ROLE_ZARZADU:
    rola = guild.get_role(role_id)
    if rola:
      overwrites[rola] = dostep

  baza = imie_nazwisko_ic or interaction.user.display_name
  temat = f"Ticket {prefiks.upper()} | Autor ID: {interaction.user.id}"
  if imie_nazwisko_ic:
    temat += f" | IC: {imie_nazwisko_ic}"
  try:
    kanal = await guild.create_text_channel(
        name=normalizuj_nazwe_ticketu(f"{prefiks}-{baza}"),
        topic=temat[:1024],
        overwrites=overwrites,
        category=category,
    )
  except discord.Forbidden:
    await interaction.followup.send(
        "❌ Bot nie ma uprawnień do tworzenia kanałów.", ephemeral=True
    )
    return

  ikona_serwera = guild.icon.url if guild.icon else None
  embed.set_author(name="LOS SANTOS CUSTOMS  •  Centrum Obsługi", icon_url=ikona_serwera)
  if ikona_serwera:
    embed.set_thumbnail(url=ikona_serwera)
  if kategoria_key == "raport" and imie_nazwisko_ic:
    embed.add_field(
        name="👤  Imię i nazwisko IC",
        value=f"```{imie_nazwisko_ic.replace('`', '')}```",
        inline=False,
    )
    embed.add_field(name="🙋  Ticket otworzył", value=interaction.user.mention, inline=True)
  embed.add_field(name="🟡  Status", value="Oczekuje na Zarząd", inline=True)
  if kategoria_key != "raport":
    embed.add_field(name="👤  Zgłaszający", value=interaction.user.mention, inline=True)
    embed.add_field(
        name="🕒  Otwarto",
        value=f"<t:{int(datetime.now(timezone.utc).timestamp())}:R>",
        inline=True,
    )
  embed.timestamp = datetime.now(timezone.utc)
  embed.set_footer(text=stopka)
  # Zarząd pingowany przy raporcie i kontakcie; skarga i odwołanie bez pingu
  pinguj = kategoria_key == "kontakt_zarzad"
  tresc = (
      f"🔔 <@&{ROL_PING_ZARZAD_ID}> | {interaction.user.mention}"
      if pinguj
      else f"{interaction.user.mention} ⏳ Oczekuj na odpowiedź Zarządu."
  )
  if kategoria_key == "raport":
    tresc = None  # raport nie pinguje Zarządu
  await kanal.send(
      content=tresc,
      embed=embed,
      view=widok,
      allowed_mentions=discord.AllowedMentions(
          roles=pinguj, users=True, everyone=False
      ),
  )
  if kategoria_key == "raport":
    await kanal.send(
        f"# {interaction.user.mention} Zapoznaj się z informacjami powyżej,"
        " wyślij screen zaakceptowanego podania i spinguj Zarząd LSC",
        allowed_mentions=discord.AllowedMentions(
            users=True, roles=False, everyone=False
        ),
    )
  await log_ticketu(guild, interaction.user, kanal, "Ticket otwarty")
  await interaction.followup.send(
      f"✅ Utworzono ticket: {kanal.mention}", ephemeral=True
  )


async def przejmij_ticket(
    view: discord.ui.View,
    interaction: discord.Interaction,
    button: discord.ui.Button,
):
  """Aktualizuje embed ticketu zamiast wysyłać osobną wiadomość."""
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może przejąć ticket.", ephemeral=True
    )
    return
  button.disabled = True
  button.label = f"Przejęty: {interaction.user.display_name[:20]}"
  button.style = discord.ButtonStyle.success
  if not interaction.message or not interaction.message.embeds:
    await interaction.response.edit_message(view=view)
    return

  embed = interaction.message.embeds[0].copy()
  embed.color = KOLOR_LSC_NIEBIESKI
  nazwa = "🔵  Status: w trakcie rozpatrywania"
  wartosc = f"Przejęty przez {interaction.user.mention}"
  for i, pole in enumerate(embed.fields):
    if "Status" in (pole.name or ""):
      embed.set_field_at(i, name=nazwa, value=wartosc, inline=True)
      break
  else:
    embed.add_field(name=nazwa, value=wartosc, inline=True)
  await interaction.response.edit_message(embed=embed, view=view)


class WyborKategoriiTicketuSelect(discord.ui.Select):

  def __init__(self):
    options = [
        discord.SelectOption(
            label="Ticket Raport",
            description="Przyjęcie i raporty służby",
            value="raport",
            emoji="📋",
        )
    ] + [
        discord.SelectOption(label=nazwa, value=klucz, emoji=ikona)
        for klucz, (_, nazwa, ikona, _) in KATEGORIE_SPRAW.items()
    ]
    super().__init__(
        placeholder="🔧 · Wybierz kategorię ticketu",
        options=options,
        custom_id="lsc_ticket_category_select",
    )

  async def callback(self, interaction: discord.Interaction):
    wybrana = self.values[0]
    if wybrana == "raport":
      await interaction.response.send_modal(RaportDaneIcModal())
    else:
      await utworz_ticket_lsc(interaction, wybrana)


class PanelTworzeniaTicketowView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)
    self.add_item(WyborKategoriiTicketuSelect())


def zbuduj_embed_panelu_ticketow(guild: discord.Guild | None) -> discord.Embed:
  kreska = f"{LINIA_ODZNAKI_KOMPAKT}\n"
  opis = (
      "Witaj w centrum obsługi **Los Santos Customs**.\n"
      "Wybierz odpowiednią kategorię z **menu poniżej**, a otworzymy dla"
      " Ciebie prywatny kanał.\n"
      + kreska
      + "### 📋  Ticket Raport\n"
      "Przyjęcie do LSC oraz raporty ze służby.\n"
      "> Podaj **imię i nazwisko IC** i wyślij SS przyjętego podania.\n"
      "### 👑  Kontakt Zarząd\n"
      "Urlopy, awanse, współpraca i pozostałe sprawy.\n"
      "> Uzupełnij wzór i **krótko opisz**, z czym przychodzisz.\n"
      "### ⚖️  Skarga\n"
      "Zgłoszenie niewłaściwego zachowania lub łamania regulaminu.\n"
      "> Uzupełnij wzór i **koniecznie dołącz dowody** (SS / klip).\n"
      "### 🔻  Odwołanie od minusa\n"
      "Gdy uważasz, że otrzymana kara jest niesłuszna.\n"
      "> Uzupełnij wzór i **uzasadnij** swoje stanowisko.\n"
      + kreska
      + "### 📌  Zasady\n"
      "▫️ Jedna sprawa to jeden ticket.\n"
      "▫️ Pisz konkretnie i kulturalnie.\n"
      "▫️ Cierpliwie czekaj na odpowiedź Zarządu."
  )
  embed = discord.Embed(
      title="🎫  CENTRUM OBSŁUGI  •  TICKETY",
      description=opis,
      color=discord.Color.from_str("#C0392B"),
  )
  stopka = "© 2026 Los Santos Customs  •  OsloRP × System Ticketów"
  if LOGO_LSC_PATH.exists():
    logo = "attachment://logolsc.png"
    embed.set_author(name="LOS SANTOS CUSTOMS  •  OsloRP", icon_url=logo)
    embed.set_thumbnail(url=logo)
    embed.set_footer(text=stopka, icon_url=logo)
  else:
    embed.set_author(name="LOS SANTOS CUSTOMS  •  OsloRP")
    embed.set_footer(text=stopka)
  return embed


# ==============================================================================
# 6. MODUŁ ZARZĄDZANIA LISTĄ ODZNAK, AWANSÓW, DEGRADÓW I ZWOLNIEŃ (SUPABASE)
# ==============================================================================
def _normalizuj_nazwe(tekst: str) -> str:
  bez_znakow = unicodedata.normalize("NFKD", tekst.lower())
  bez_diakrytykow = "".join(
      ch for ch in bez_znakow if not unicodedata.combining(ch)
  )
  return re.sub(r"[^a-z0-9]+", " ", bez_diakrytykow).strip()


def znajdz_stopien_po_nazwie_lub_kluczu(tekst: str) -> dict | None:
  norm = _normalizuj_nazwe(tekst)
  if not norm:
    return None

  aliasy: dict[str, str] = {
      "szef": "szef",
      "zastepca": "zastepca",
      "zastepca szefa": "zastepca",
      "v lider": "zastepca",
      "vlider": "zastepca",
      "asystent": "asystent",
      "kierownik": "kierownik",
      "inzynier": "inzynier",
      "inz": "inzynier",
      "trial inzynier": "trial_inzynier",
      "trial inz": "trial_inzynier",
      "majster": "majster",
      "fachowiec": "fachowiec",
      "starszy mechanik": "starszy_mechanik",
      "st mechanik": "starszy_mechanik",
      "s mechanik": "starszy_mechanik",
      "mechanik": "mechanik",
      "mlodszy mechanik": "mlodszy_mechanik",
      "ml mechanik": "mlodszy_mechanik",
      "m mechanik": "mlodszy_mechanik",
      "praktykant": "praktykant",
      "prakt": "praktykant",
  }

  if norm in aliasy:
    klucz = aliasy[norm]
    return next((s for s in STOPIE_HIERARCHIA if s["key"] == klucz), None)

  for s in STOPIE_HIERARCHIA:
    if norm == _normalizuj_nazwe(str(s["key"])) or norm == _normalizuj_nazwe(
        str(s["nazwa"])
    ):
      return s

  dopasowania = [
      s
      for s in STOPIE_HIERARCHIA
      if norm in _normalizuj_nazwe(str(s["nazwa"]))
      or _normalizuj_nazwe(str(s["nazwa"])) in norm
  ]
  if len(dopasowania) == 1:
    return dopasowania[0]

  return None


def wykryj_obecny_stopien_czlonka(member: discord.Member | None) -> dict | None:
  if not member:
    return None
  role_ids = {r.id for r in member.roles}
  for s in STOPIE_HIERARCHIA:
    if int(s["role_id"]) in role_ids:
      return s
  return None


def pobierz_sasiedni_stopien(
    obecny_stopien: dict | None, kierunek: int
) -> dict | None:
  if obecny_stopien is None:
    return STOPIE_HIERARCHIA[-1] if kierunek > 0 else None

  idx = next(
      (
          i
          for i, s in enumerate(STOPIE_HIERARCHIA)
          if s["key"] == obecny_stopien["key"]
      ),
      None,
  )
  if idx is None:
    return None

  nowy_idx = idx - kierunek
  if nowy_idx < 0 or nowy_idx >= len(STOPIE_HIERARCHIA):
    return None
  return STOPIE_HIERARCHIA[nowy_idx]


def znajdz_osobe_na_dc(
    guild: discord.Guild | None, nazwa_osoby: str
) -> discord.Member | None:
  if not guild or not nazwa_osoby.strip():
    return None

  bez_prefiksu_nr = re.sub(
      r"^\s*\[?\d+\]?\s*[-–—]?\s*", "", nazwa_osoby.strip()
  )
  cel = _normalizuj_nazwe(bez_prefiksu_nr or nazwa_osoby)
  if not cel:
    return None

  tokens_cel = [t for t in cel.split() if len(t) >= 2]
  if not tokens_cel:
    return None

  najlepszy_member: discord.Member | None = None
  najlepszy_wynik = 0

  for m in guild.members:
    if m.bot:
      continue
    kandydaci = [
        _normalizuj_nazwe(m.display_name),
        _normalizuj_nazwe(m.global_name or ""),
        _normalizuj_nazwe(m.name),
    ]
    for k in kandydaci:
      if not k:
        continue
      wynik = 0
      if k == cel:
        wynik = 100
      elif all(re.search(rf"\b{re.escape(tok)}\b", k) for tok in tokens_cel):
        wynik = 80 + len(tokens_cel)
      elif cel in k:
        wynik = 65
      if wynik > najlepszy_wynik:
        najlepszy_wynik = wynik
        najlepszy_member = m

  return najlepszy_member if najlepszy_wynik >= 75 else None


def format_wpis_odznaki(item: dict) -> str:
  numer = str(item.get("numer", "")).strip()
  osoba = str(item.get("osoba", "")).strip()
  return f"[{numer}] - {osoba}"


def parsuj_numer_i_osobe(tekst: str) -> tuple[str | None, str | None]:
  match = re.match(r"^\s*\[?(\d+)\]?\s+(.+?)\s*$", tekst.strip())
  if not match:
    return None, None
  return match.group(1).strip(), match.group(2).strip()


def parsuj_usuniecie_odznaki(tekst: str) -> tuple[str | None, str | None]:
  czysty = re.sub(r"^\s*[-–—+]\s*", "", tekst.strip())
  match = re.match(r"^\[?(\d+)\]?(?:\s+(.+))?$", czysty)
  if not match:
    return None, None
  numer = match.group(1).strip()
  osoba = match.group(2).strip() if match.group(2) else None
  return numer, osoba


def odczytaj_range_manualnie(
    numer: str, guild: discord.Guild | None = None
) -> tuple[str, int | None, int | None]:
  match = re.search(r"(\d+)", str(numer))
  wartosc = int(match.group(1)) if match else None

  if wartosc is not None:
    for r in RECZNIE_RANGI_ODZNAK:
      min_nr = r.get("min_nr")
      max_nr = r.get("max_nr")
      if isinstance(min_nr, int) and isinstance(max_nr, int):
        if min_nr <= wartosc <= max_nr:
          role_id = int(r["role_id"]) if r.get("role_id") else None
          if role_id:
            return f"<@&{role_id}>", role_id, wartosc
          nazwa_reczna = str(r.get("nazwa", "")).strip()
          if nazwa_reczna:
            return nazwa_reczna, None, wartosc
          rola = guild.get_role(role_id) if guild and role_id else None
          return (
              rola.name.strip() if rola and rola.name else "Ranga",
              role_id,
              wartosc,
          )

  return "Poza zakresem", None, wartosc


def _nazwa_sekcji_roli(guild: discord.Guild | None, sek: dict) -> str:
  role_id = int(sek.get("role_id", 0) or 0)
  if role_id:
    return f"> <@&{role_id}>"
  nazwa_reczna = str(sek.get("nazwa", "")).strip()
  if nazwa_reczna:
    return f"> {nazwa_reczna}"
  return f"> Sekcja {sek.get('key', '')}"


def _wyciagnij_liczbe_odznaki(numer: str) -> int | None:
  match = re.search(r"(\d+)", str(numer))
  if not match:
    return None
  return int(match.group(1))


def dopasuj_sekcje_po_widelkach(
    stan: dict, numer: str
) -> tuple[str | None, dict | None]:
  wartosc = _wyciagnij_liczbe_odznaki(numer)
  if wartosc is None:
    return None, None

  for sek in stan.get("kolejnosc", []):
    min_nr = sek.get("min_nr")
    max_nr = sek.get("max_nr")
    if isinstance(min_nr, int) and isinstance(max_nr, int):
      if min_nr <= wartosc <= max_nr:
        return str(sek["key"]), sek

    zakres = str(sek.get("zakres", "")).strip()
    if zakres:
      match = re.search(
          r"(\d+)\s*(?:do|-|–|—|to)\s*(\d+)", zakres, flags=re.IGNORECASE
      )
      if match:
        a, b = int(match.group(1)), int(match.group(2))
        if min(a, b) <= wartosc <= max(a, b):
          return str(sek["key"]), sek

  return None, None


def znajdz_pierwszy_wolny_numer_w_stopniu(
    stan: dict, stopien: dict, wykluczone_numery: set[str] | None = None
) -> str | None:
  min_nr = stopien.get("min_nr")
  max_nr = stopien.get("max_nr")
  if not isinstance(min_nr, int) or not isinstance(max_nr, int):
    return None

  zajete_ints: set[int] = set()
  for lista in stan.get("wpisy", {}).values():
    for item in lista:
      val = _wyciagnij_liczbe_odznaki(str(item.get("numer", "")))
      if val is not None:
        zajete_ints.add(val)

  if wykluczone_numery:
    for raw_nr in wykluczone_numery:
      val = _wyciagnij_liczbe_odznaki(raw_nr)
      if val is not None:
        zajete_ints.add(val)

  for kandydat in range(min_nr, max_nr + 1):
    if kandydat not in zajete_ints:
      return str(kandydat)
  return None


def _domyslny_stan_odznak() -> dict:
  return {
      "channel_id": KANAL_ODZNAKI_ID,
      "message_id": None,
      "kolejnosc": [dict(r) for r in RECZNIE_RANGI_ODZNAK],
      "wpisy": {r["key"]: [] for r in RECZNIE_RANGI_ODZNAK},
      "oczekujace": {},
  }


def _migracja_starego_stanu(dane: dict) -> dict:
  if "kolejnosc" in dane and "wpisy" in dane:
    dane.setdefault("channel_id", KANAL_ODZNAKI_ID)
    dane.setdefault("message_id", None)
    dane.setdefault("oczekujace", {})
    for sek in dane["kolejnosc"]:
      if sek.get("key") == "r_10_12" or (
          sek.get("min_nr") == 10 and sek.get("max_nr") == 12
      ):
        sek["key"] = "r_10_13"
        sek["max_nr"] = 13
      sek.pop("zakres", None)
    return dane

  nowy = _domyslny_stan_odznak()
  nowy["channel_id"] = dane.get("channel_id", KANAL_ODZNAKI_ID)
  nowy["message_id"] = dane.get("message_id")
  nowy["oczekujace"] = dane.get("oczekujace", {})

  stare_sekcje = dane.get("sekcje", {})
  if isinstance(stare_sekcje, dict):
    for _, lista_wpisow in stare_sekcje.items():
      if isinstance(lista_wpisow, list):
        for w in lista_wpisow:
          if isinstance(w, dict) and "numer" in w and "osoba" in w:
            nr = str(w["numer"]).strip()
            sek_key, _ = dopasuj_sekcje_po_widelkach(nowy, nr)
            docelowy_key = sek_key or "r_1100855989256863764"
            nowy["wpisy"].setdefault(docelowy_key, []).append({
                "numer": nr,
                "osoba": str(w["osoba"]).strip(),
                "user_id": w.get("user_id"),
            })
  return nowy


def _zapisz_plik_lokalny(stan: dict) -> None:
  try:
    PLIK_STANU_ODZNAK.write_text(
        json.dumps(stan, ensure_ascii=False, indent=2), encoding="utf-8"
    )
  except Exception as e:
    print(f"Błąd zapisu lokalnego cache odznak: {e}")


class BladBazy(RuntimeError):
  """Nie udało się odczytać lub zapisać danych w Supabase."""


def _pobierz_z_supabase_sync() -> dict:
  """Zwraca {} tylko gdy baza odpowiada, ale nie ma jeszcze danych."""
  query = urllib.parse.urlencode(
      {"id": f"eq.{SUPABASE_ROW_ID}", "select": "state"}
  )
  req = urllib.request.Request(
      f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLE}?{query}",
      headers={
          "apikey": SUPABASE_KEY,
          "Authorization": f"Bearer {SUPABASE_KEY}",
          "Accept": "application/json",
      },
  )
  try:
    with urllib.request.urlopen(req, timeout=8) as resp:
      rows = json.loads(resp.read().decode("utf-8"))
    if rows == []:
      return {}
    state = rows[0]["state"]
    if isinstance(state, str):
      state = json.loads(state)
    if not isinstance(state, dict):
      raise ValueError("nieprawidłowy format pola state")
    return state
  except Exception as e:
    print(f"Supabase GET błąd: {e}")
    raise BladBazy("Błąd odczytu z Supabase") from e


def _zapisz_do_supabase_sync(stan: dict) -> None:
  payload = [{
      "id": SUPABASE_ROW_ID,
      "state": stan,
      "updated_at": datetime.now(timezone.utc).isoformat(),
  }]
  req = urllib.request.Request(
      f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLE}?on_conflict=id",
      data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
      headers={
          "apikey": SUPABASE_KEY,
          "Authorization": f"Bearer {SUPABASE_KEY}",
          "Content-Type": "application/json",
          "Prefer": "resolution=merge-duplicates,return=minimal",
      },
      method="POST",
  )
  try:
    with urllib.request.urlopen(req, timeout=8):
      pass
  except Exception as e:
    print(f"Supabase UPSERT błąd: {e}")
    raise BladBazy("Błąd zapisu do Supabase") from e


def _wczytaj_plik_lokalny() -> dict | None:
  if not PLIK_STANU_ODZNAK.exists():
    return None
  try:
    dane = json.loads(PLIK_STANU_ODZNAK.read_text(encoding="utf-8"))
  except Exception as e:
    # Uszkodzony plik to też nie powód, żeby zaczynać od pustej listy
    raise BladBazy("Uszkodzony plik stan_odznak.json") from e
  return _migracja_starego_stanu(dane)


def wczytaj_stan_odznak() -> dict:
  if SUPABASE_URL and SUPABASE_KEY:
    # Przy błędzie leci wyjątek: nie wracamy do pustej ani starej kopii
    dane = _pobierz_z_supabase_sync()
    if dane:
      stan = _migracja_starego_stanu(dane)
      _zapisz_plik_lokalny(stan)
      return stan
  return _wczytaj_plik_lokalny() or _domyslny_stan_odznak()


def zapisz_stan_odznak(stan: dict) -> None:
  if SUPABASE_URL and SUPABASE_KEY:
    _zapisz_do_supabase_sync(stan)
  _zapisz_plik_lokalny(stan)


@bot.tree.error
async def on_app_command_error(
    interaction: discord.Interaction, error: app_commands.AppCommandError
):
  oryginal = getattr(error, "original", error)
  print(f"Błąd komendy: {oryginal!r}")
  tekst = (
      "❌ Baza danych jest niedostępna. Sprawdź, co zdążyło się wykonać,"
      " i spróbuj później."
      if isinstance(oryginal, BladBazy)
      else "❌ Wystąpił błąd komendy."
  )
  if interaction.response.is_done():
    await interaction.followup.send(tekst, ephemeral=True)
  else:
    await interaction.response.send_message(tekst, ephemeral=True)


async def wczytaj_stan_odznak_async() -> dict:
  return await asyncio.to_thread(wczytaj_stan_odznak)


async def zapisz_stan_odznak_async(stan: dict) -> None:
  await asyncio.to_thread(zapisz_stan_odznak, stan)


def _klucz_numeryczny(wpis: dict) -> tuple[int, str]:
  num = _wyciagnij_liczbe_odznaki(str(wpis.get("numer", "")))
  return (num if num is not None else 999999, str(wpis.get("numer", "")))


def _znajdz_lub_utworz_range(
    stan: dict,
    role_id: int,
    nazwa: str = "",
    min_nr: int | None = None,
    max_nr: int | None = None,
) -> str:
  kolejnosc: list[dict] = stan.setdefault("kolejnosc", [])
  wpisy: dict[str, list[dict]] = stan.setdefault("wpisy", {})

  for r in kolejnosc:
    if (
        min_nr is not None
        and max_nr is not None
        and r.get("min_nr") == min_nr
        and r.get("max_nr") == max_nr
    ):
      if nazwa.strip() and not str(r.get("nazwa", "")).strip():
        r["nazwa"] = nazwa.strip()
      if role_id and not r.get("role_id"):
        r["role_id"] = role_id
      key = str(r["key"])
      wpisy.setdefault(key, [])
      return key

    if int(r.get("role_id", 0) or 0) == role_id and not (
        min_nr is not None
        and r.get("min_nr") is not None
        and r.get("min_nr") != min_nr
    ):
      if nazwa.strip() and not str(r.get("nazwa", "")).strip():
        r["nazwa"] = nazwa.strip()
      key = str(r["key"])
      wpisy.setdefault(key, [])
      return key

  key = (
      f"r_{min_nr:02d}_{max_nr:02d}"
      if isinstance(min_nr, int) and isinstance(max_nr, int)
      else f"r_{role_id}"
  )
  kolejnosc.append({
      "key": key,
      "role_id": role_id,
      "nazwa": nazwa.strip(),
      "min_nr": min_nr,
      "max_nr": max_nr,
  })
  wpisy.setdefault(key, [])
  return key


def _znajdz_wpis_po_numerze(
    wpisy_map: dict[str, list[dict]], numer: str
) -> tuple[str | None, int | None, dict | None]:
  cel = numer.strip()
  for sec_key, lista in wpisy_map.items():
    for idx, item in enumerate(lista):
      if str(item.get("numer", "")).strip() == cel:
        return sec_key, idx, item
  return None, None, None


def zbuduj_embed_listy_odznak(
    stan: dict, guild: discord.Guild | None = None
) -> discord.Embed:
  linie: list[str] = ["ODZNAKI"]
  kolejnosc: list[dict] = stan.get("kolejnosc", [])
  wpisy_map: dict[str, list[dict]] = stan.get("wpisy", {})

  for sek in kolejnosc:
    key = str(sek.get("key", ""))
    naglowek = _nazwa_sekcji_roli(guild, sek)
    linie.append("")
    linie.append(naglowek)

    lista = sorted(wpisy_map.get(key, []), key=_klucz_numeryczny)
    if lista:
      for item in lista:
        linie.append(format_wpis_odznaki(item))

  opis = "\n".join(linie).strip()
  if len(opis) > 3900:
    opis = opis[:3895] + "\n..."

  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × ODZNAKI",
      description=opis,
      color=KOLOR_LSC_FIOLET,
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × Lista Odznak")
  wymus_max_szerokosc_embeda(embed)
  return embed


async def _znajdz_istniejacy_embed_odznak(
    ch: discord.TextChannel, bot_user_id: int | None
) -> discord.Message | None:
  try:
    async for m in ch.history(limit=25):
      if bot_user_id and m.author.id != bot_user_id:
        continue
      for emb in m.embeds:
        if emb.title and "ODZNAKI" in emb.title.upper():
          return m
  except Exception:
    pass
  return None


async def synchronizuj_embed_odznak(
    guild: discord.Guild, stan: dict
) -> discord.Message | None:
  ch = guild.get_channel(KANAL_ODZNAKI_ID)
  if not isinstance(ch, discord.TextChannel):
    return None

  embed = zbuduj_embed_listy_odznak(stan, guild=guild)
  msg_id = stan.get("message_id")
  target_msg: discord.Message | None = None

  if msg_id:
    try:
      target_msg = await ch.fetch_message(int(msg_id))
    except discord.NotFound:
      target_msg = None

  if target_msg is None:
    target_msg = await _znajdz_istniejacy_embed_odznak(
        ch, bot.user.id if bot.user else None
    )
    if target_msg:
      stan["message_id"] = target_msg.id
      await zapisz_stan_odznak_async(stan)

  if target_msg is not None:
    await target_msg.edit(
        embed=embed,
        allowed_mentions=discord.AllowedMentions.none(),
    )
    return target_msg

  nowa_msg = await ch.send(
      embed=embed,
      allowed_mentions=discord.AllowedMentions.none(),
  )
  stan["message_id"] = nowa_msg.id
  await zapisz_stan_odznak_async(stan)
  return nowa_msg


def zbuduj_embed_oczekujacej_zmiany_odznaki(
    tytul_akcji: str,
    blok_zmian: str,
    wywolujacy: discord.Member,
    kolor: discord.Color = KOLOR_LSC_ZLOTO,
) -> discord.Embed:
  opis = (
      f"```text\n{blok_zmian}\n```"
      "📌 · **Status:** Lista odznak została już zaktualizowana\n"
      "👇 · Kliknij **Potwierdź zmianę w grze**, gdy przeniesiesz odznakę w"
      " grze (lub **Anuluj**, aby cofnąć zmianę).\n"
      f"{LINIA_ODZNAKI_KOMPAKT}\n"
      f"🛡️ · **Wystawił:** **{czysta_wartosc_kodu(wywolujacy.display_name)}**"
  )
  embed = discord.Embed(
      title=f"🔧 LSC 🔧 | {tytul_akcji}",
      description=opis,
      color=kolor,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × Potwierdzenia w Grze")
  return embed


async def wyslij_oczekujaca_zmiane_odznaki(
    guild: discord.Guild,
    stan: dict,
    tytul_akcji: str,
    blok_zmian: str,
    wywolujacy: discord.Member,
    akcja_payload: dict,
    kolor: discord.Color = KOLOR_LSC_ZLOTO,
) -> bool:
  ch = guild.get_channel(KANAL_POTWIERDZEN_W_GRZE_ID)
  if not isinstance(ch, discord.TextChannel):
    return False

  embed = zbuduj_embed_oczekujacej_zmiany_odznaki(
      tytul_akcji=tytul_akcji,
      blok_zmian=blok_zmian,
      wywolujacy=wywolujacy,
      kolor=kolor,
  )
  msg = await ch.send(
      embed=embed,
      view=PotwierdzZmianeOdznakiView(),
      allowed_mentions=discord.AllowedMentions.none(),
  )
  stan.setdefault("oczekujace", {})[str(msg.id)] = akcja_payload
  await zapisz_stan_odznak_async(stan)
  return True


async def dodaj_odznake_do_listy(
    guild: discord.Guild,
    zarzadzajacy: discord.Member,
    numer_czysty: str,
    osoba_czysty: str,
    zrodlo_komendy: str = "nadajodznake",
    wskazany_czlonek: discord.Member | None = None,
    wyslij_potwierdzenie_w_grze: bool = False,
) -> tuple[bool, str, str]:
  stan = await wczytaj_stan_odznak_async()
  sec_istniejace, _, _ = _znajdz_wpis_po_numerze(stan["wpisy"], numer_czysty)
  if sec_istniejace:
    return (
        False,
        f"⚠️ Odznaka `{numer_czysty}` jest już przypisana na liście.",
        "",
    )

  sek_widelki, _ = dopasuj_sekcje_po_widelkach(stan, numer_czysty)
  if sek_widelki is None:
    return (
        False,
        f"⚠️ Nie znaleziono przypisania dla numeru odznaki `{numer_czysty}`.",
        "",
    )

  tekst_rangi, role_id_rangi, _ = odczytaj_range_manualnie(
      numer_czysty, guild
  )
  target_key = sek_widelki or _znajdz_lub_utworz_range(
      stan,
      role_id=role_id_rangi or 0,
      nazwa="" if role_id_rangi else tekst_rangi,
  )

  dopasowany = wskazany_czlonek or znajdz_osobe_na_dc(guild, osoba_czysty)
  stan["wpisy"].setdefault(target_key, []).append({
      "numer": numer_czysty,
      "osoba": osoba_czysty,
      "user_id": dopasowany.id if dopasowany else None,
  })
  await zapisz_stan_odznak_async(stan)
  await synchronizuj_embed_odznak(guild, stan)

  if wyslij_potwierdzenie_w_grze:
    blok_dodania = f"+ [{numer_czysty}] {osoba_czysty}"
    await wyslij_oczekujaca_zmiane_odznaki(
        guild,
        stan,
        tytul_akcji="NADANIE ODZNAKI",
        blok_zmian=blok_dodania,
        wywolujacy=zarzadzajacy,
        akcja_payload={
            "typ": "dodaj_odznake",
            "log_linia": blok_dodania,
            "cofniecia": [{
                "akcja": "usun_nowy",
                "nowy_numer": numer_czysty,
            }],
        },
        kolor=KOLOR_LSC_ZIELONY,
    )

  log_linia = f"+ {numer_czysty} {osoba_czysty}"
  await wyslij_log_komendy(
      guild,
      zarzadzajacy,
      zrodlo_komendy,
      f"`{log_linia}` | Ranga: `{tekst_rangi}`",
  )
  return (
      True,
      f"✅ Dodano `{log_linia}` ({tekst_rangi}) do listy odznak.",
      tekst_rangi,
  )


def zbuduj_embed_zmiany_kadrowej(
    tytul_embeda: str,
    linie_awanse: list[str],
    zatwierdzil: discord.Member,
    kolor: discord.Color = KOLOR_LSC_NIEBIESKI,
) -> discord.Embed:
  opis_aw = (
      "📋 **ZMIANY KADROWE LSC**\n"
      f"{LINIA_SZEROKA}\n"
      + "\n\n".join(linie_awanse)
      + "\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      f"{LINIA_SZEROKA}\n"
      f"👑 · **Zatwierdził:** {format_tylko_ping(zatwierdzil)}"
  )
  embed_aw = discord.Embed(
      title=tytul_embeda,
      description=opis_aw,
      color=kolor,
      timestamp=datetime.now(timezone.utc),
  )
  embed_aw.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × Awanse i Degrady")
  return embed_aw


def _format_pozycji_do_podsumowania(
    pozycja: dict,
    member: discord.Member | None,
    zarzadzajacy: discord.Member,
) -> str:
  osoba_nazwa = str(pozycja.get("osoba") or "").strip()
  czysty_nick = osoba_nazwa.replace("`", "'").replace("*", "").strip()
  wzmianka = (
      member.mention
      if member
      else (
          f"<@{pozycja['user_id']}>"
          if pozycja.get("user_id")
          else f"**{czysty_nick}**"
      )
  )
  stary_numer = str(pozycja.get("stary_numer") or "").strip()
  nowy_numer = str(pozycja.get("nowy_numer") or "").strip()
  zmienia_odznake = bool(pozycja.get("zmienia_odznake", True))
  powod = czysta_wartosc_kodu(str(pozycja.get("powod") or "Brak"))

  if not zmienia_odznake or not nowy_numer:
    odznaka_linia = (
        f"Odznaka bez zmian [{stary_numer}]"
        if stary_numer
        else "Odznaka bez zmian"
    )
  elif stary_numer and stary_numer != nowy_numer:
    odznaka_linia = f"Odznaka [{stary_numer}] na [{nowy_numer}]"
  else:
    odznaka_linia = f"Odznaka [{nowy_numer}]"

  return (
      f"- {wzmianka} ({czysty_nick})\n"
      f"- {odznaka_linia}\n"
      f"- Powód: {powod}"
  )


def zbuduj_embed_podsumowania_kadrowego(
    linie_awanse: list[str],
    linie_degrady: list[str],
    linie_loty: list[str],
    zatwierdzil: discord.Member,
) -> discord.Embed:
  sekcje: list[str] = []

  if linie_awanse:
    sekcje.append(
        "⬆️ **AWANSE**\n"
        f"{LINIA_SZEROKA}\n"
        + "\n\n".join(linie_awanse)
    )

  if linie_degrady:
    sekcje.append(
        "⬇️ **DEGRADY**\n"
        f"{LINIA_SZEROKA}\n"
        + "\n\n".join(linie_degrady)
    )

  if linie_loty:
    sekcje.append(
        "➖ **LOTY**\n"
        f"{LINIA_SZEROKA}\n"
        + "\n\n".join(linie_loty)
    )

  sekcje.append(
      "📋 **DODATKOWE INFORMACJE**\n"
      f"{LINIA_SZEROKA}\n"
      f"👑 · **Decyzja:** <@&{ROL_PING_ZARZAD_ID}>"
  )

  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × NIEDZIELNE PODSUMOWANIE KADROWE",
      description="\n\n".join(sekcje),
      color=KOLOR_LSC_NIEBIESKI,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(
      text="🔧 LSC 🔧 | OsloRP × NIEDZIELNE PODSUMOWANIE KADROWE"
  )
  return embed


async def zastosuj_zmiane_kadrowa_bez_listy_odznak(
    guild: discord.Guild,
    pozycja: dict,
    zarzadzajacy: discord.Member,
) -> tuple[str, str, str, discord.Member | None]:
  typ = str(pozycja.get("typ", "awans")).lower()
  nowy_stopien_key = str(pozycja.get("nowy_stopien_key", ""))
  nowy_stopien = next(
      (s for s in STOPIE_HIERARCHIA if s["key"] == nowy_stopien_key), None
  )
  if not nowy_stopien:
    return (
        "⚠️ Nieznany stopień docelowy",
        "• Błąd konfiguracji stopnia",
        "• Błąd konfiguracji stopnia",
        None,
    )

  stary_stopien_nazwa = str(pozycja.get("stary_stopien_nazwa") or "Brak")
  nowy_stopien_nazwa = str(nowy_stopien["nazwa"])
  stary_numer = str(pozycja.get("stary_numer") or "")
  nowy_numer = str(pozycja.get("nowy_numer") or stary_numer)
  osoba_nazwa = str(pozycja.get("osoba") or "").strip()
  user_id = pozycja.get("user_id")
  powod = str(pozycja.get("powod") or "Brak").strip()
  zmienia_odznake = bool(pozycja.get("zmienia_odznake", True))
  if not zmienia_odznake:
    nowy_numer = stary_numer

  member: discord.Member | None = None
  if user_id:
    member = guild.get_member(int(user_id))
    if not member:
      try:
        member = await guild.fetch_member(int(user_id))
      except discord.NotFound:
        member = None
  if not member and osoba_nazwa:
    member = znajdz_osobe_na_dc(guild, osoba_nazwa)

  if not osoba_nazwa and member:
    osoba_nazwa = re.sub(r"^\[[^\]]+\]\s*", "", member.display_name).strip()

  odznaka_zmieniona = bool(
      zmienia_odznake and nowy_numer and nowy_numer != stary_numer
  )

  info_role = ""
  if member:
    wszystkie_role_stopni = {
        int(s["role_id"]) for s in STOPIE_HIERARCHIA if s.get("role_id")
    }
    nowa_rola_id = int(nowy_stopien["role_id"])
    nowa_rola = guild.get_role(nowa_rola_id)

    role_do_zdjecia: list[discord.Role] = []
    for r in member.roles:
      if r.id in wszystkie_role_stopni and r.id != nowa_rola_id:
        role_do_zdjecia.append(r)

    try:
      if role_do_zdjecia:
        await member.remove_roles(
            *role_do_zdjecia,
            reason=(
                f"{typ.upper()} na {nowy_stopien_nazwa} przez"
                f" {zarzadzajacy.display_name}"
            ),
        )
      if nowa_rola and nowa_rola not in member.roles:
        await member.add_roles(
            nowa_rola,
            reason=(
                f"{typ.upper()} na {nowy_stopien_nazwa} przez"
                f" {zarzadzajacy.display_name}"
            ),
        )
      info_role = f"rola: **{nowy_stopien_nazwa}**"
    except discord.Forbidden:
      info_role = "brak uprawnień do zmiany ról"

    if nowy_numer and osoba_nazwa:
      nowy_nick = zbuduj_nick_pracownika(nowy_numer, osoba_nazwa)
      try:
        await member.edit(
            nick=nowy_nick,
            reason=(
                f"Aktualizacja nicku po zmianie odznaki na [{nowy_numer}]"
            ),
        )
      except discord.Forbidden:
        pass
  else:
    info_role = "brak osoby na DC"

  ticket_ch = await znajdz_ticket_pracownika(guild, member, osoba_nazwa)
  if ticket_ch:
    docelowa_kat_id = int(nowy_stopien["category_id"])
    docelowa_kat = guild.get_channel(docelowa_kat_id)
    nowa_nazwa_kana = (
        zbuduj_nazwe_ticketu_odznaki(nowy_numer, osoba_nazwa)
        if nowy_numer and osoba_nazwa
        else ticket_ch.name
    )
    try:
      kwargs_edit: dict = {}
      if nowa_nazwa_kana and nowa_nazwa_kana != ticket_ch.name:
        kwargs_edit["name"] = nowa_nazwa_kana
      if (
          isinstance(docelowa_kat, discord.CategoryChannel)
          and ticket_ch.category_id != docelowa_kat.id
      ):
        kwargs_edit["category"] = docelowa_kat
      if kwargs_edit:
        await ticket_ch.edit(**kwargs_edit)
    except Exception as e:
      print(f"[TICKET EDIT ERROR] {ticket_ch.name}: {e}")

    if odznaka_zmieniona and nowy_numer:
      try:
        await ticket_ch.send(
            content=f"# Nowa Odznaka {nowy_numer}",
            allowed_mentions=discord.AllowedMentions(
                users=False, roles=False, everyone=False
            ),
        )
      except Exception as e:
        print(f"[TICKET SEND ERROR] {ticket_ch.name}: {e}")
  else:
    print(f"[TICKET NOT FOUND] osoba={osoba_nazwa}, member={member}")

  ikona = "⬆️" if typ == "awans" else "⬇️"
  etykieta_typ = "AWANS" if typ == "awans" else "DEGRAD"
  osoba_wzmianka = member.mention if member else f"**{osoba_nazwa}**"
  nr_opis = (
      f"`[{stary_numer}]` → `[{nowy_numer}]`"
      if stary_numer and nowy_numer and stary_numer != nowy_numer
      else (f"`[{nowy_numer}]`" if nowy_numer else "bez zmiany")
  )
  linia_awanse = (
      f"{ikona} **{etykieta_typ}** · {osoba_wzmianka} (**{osoba_nazwa}**)\n"
      f"↳ **Ranga:** `{stary_stopien_nazwa}` → **`{nowy_stopien_nazwa}`**\n"
      f"↳ **Odznaka:** {nr_opis}\n"
      f"↳ **Powód:** *{powod}*"
  )
  linia_podsumowanie = _format_pozycji_do_podsumowania(
      pozycja, member, zarzadzajacy
  )
  skrot_log = (
      f"{etykieta_typ}: {osoba_nazwa} ({stary_stopien_nazwa} ->"
      f" {nowy_stopien_nazwa}, {nr_opis}, {info_role})"
  )
  return skrot_log, linia_awanse, linia_podsumowanie, member


def _zastosuj_pozycje_kadrowe_w_stanie(
    guild: discord.Guild, stan: dict, pozycje: list[dict]
) -> tuple[int, list[dict]]:
  wykonano = 0
  kopie_poprzednich: list[dict] = []

  for poz in pozycje:
    if not bool(poz.get("zmienia_odznake", True)):
      continue
    stary_nr = str(poz.get("stary_numer") or "").strip()
    nowy_nr = str(poz.get("nowy_numer") or "").strip()
    osoba_poz = str(poz.get("osoba") or "").strip()
    uid_poz = poz.get("user_id")
    stopien_key = str(poz.get("nowy_stopien_key") or "")
    stopien_doc = next(
        (s for s in STOPIE_HIERARCHIA if s["key"] == stopien_key), None
    )

    if stary_nr:
      s_key, s_idx, s_item = _znajdz_wpis_po_numerze(stan["wpisy"], stary_nr)
      osoba_do_wpisu = (
          osoba_poz
          or (str(s_item.get("osoba", "")).strip() if s_item else "")
          or "Pracownik"
      )
      uid_do_wpisu = (
          uid_poz
          if uid_poz is not None
          else (s_item.get("user_id") if s_item else None)
      )
      if s_key is not None and s_idx is not None and s_item is not None:
        usuniety_stary = dict(s_item)
        stan["wpisy"][s_key].pop(s_idx)
        kopie_poprzednich.append({
            "akcja": "usun_nowy_i_przywroc_stary",
            "nowy_numer": nowy_nr,
            "stary_sek_key": s_key,
            "stary_wpis": usuniety_stary,
        })
      else:
        kopie_poprzednich.append({
            "akcja": "usun_nowy",
            "nowy_numer": nowy_nr,
        })

      if nowy_nr:
        if stopien_doc:
          doc_key = str(stopien_doc["badge_section_key"])
          _znajdz_lub_utworz_range(
              stan,
              role_id=int(stopien_doc["role_id"]),
              nazwa=str(stopien_doc["nazwa"]),
              min_nr=stopien_doc.get("min_nr"),
              max_nr=stopien_doc.get("max_nr"),
          )
        else:
          t_ranga, r_id_ranga, _ = odczytaj_range_manualnie(nowy_nr, guild)
          dop_key, _ = dopasuj_sekcje_po_widelkach(stan, nowy_nr)
          doc_key = dop_key or _znajdz_lub_utworz_range(
              stan,
              role_id=r_id_ranga or 0,
              nazwa="" if r_id_ranga else t_ranga,
          )

        zaj_s, zaj_i, _ = _znajdz_wpis_po_numerze(stan["wpisy"], nowy_nr)
        if zaj_s is not None and zaj_i is not None:
          stan["wpisy"][zaj_s].pop(zaj_i)

        stan["wpisy"].setdefault(doc_key, []).append({
            "numer": nowy_nr,
            "osoba": osoba_do_wpisu,
            "user_id": uid_do_wpisu,
        })
        wykonano += 1

    elif nowy_nr and osoba_poz:
      if stopien_doc:
        doc_key = str(stopien_doc["badge_section_key"])
        _znajdz_lub_utworz_range(
            stan,
            role_id=int(stopien_doc["role_id"]),
            nazwa=str(stopien_doc["nazwa"]),
            min_nr=stopien_doc.get("min_nr"),
            max_nr=stopien_doc.get("max_nr"),
        )
      else:
        dop_key, _ = dopasuj_sekcje_po_widelkach(stan, nowy_nr)
        doc_key = dop_key or "r_1100855989256863764"

      zaj_s, zaj_i, _ = _znajdz_wpis_po_numerze(stan["wpisy"], nowy_nr)
      if zaj_s is not None and zaj_i is not None:
        stan["wpisy"][zaj_s].pop(zaj_i)

      stan["wpisy"].setdefault(doc_key, []).append({
          "numer": nowy_nr,
          "osoba": osoba_poz,
          "user_id": uid_poz,
      })
      kopie_poprzednich.append({
          "akcja": "usun_nowy",
          "nowy_numer": nowy_nr,
      })
      wykonano += 1

  return wykonano, kopie_poprzednich


def _zastosuj_grupowe_zmiany_w_stanie(
    guild: discord.Guild,
    stan: dict,
    usuniecia_lista: list[str],
    zmiany_lista: list[list[str]],
    dodania_lista: list[list[str]],
) -> tuple[str, list[dict]]:
  usunieto_ok = 0
  zmieniono_ok = 0
  dodano_ok = 0
  uwagi: list[str] = []
  cofniecia: list[dict] = []

  for nr_usun in usuniecia_lista:
    sec_key, idx, item = _znajdz_wpis_po_numerze(stan["wpisy"], nr_usun)
    if sec_key is not None and idx is not None and item is not None:
      usuniety = dict(stan["wpisy"][sec_key].pop(idx))
      usunieto_ok += 1
      cofniecia.append({
          "akcja": "przywroc_wpis",
          "sek_key": sec_key,
          "wpis": usuniety,
      })
    else:
      uwagi.append(f"brak #{nr_usun} do usunięcia")

  for para in zmiany_lista:
    if len(para) < 2:
      continue
    stary_nr, nowy_nr = str(para[0]).strip(), str(para[1]).strip()

    sec_key, idx, item = _znajdz_wpis_po_numerze(stan["wpisy"], stary_nr)
    if sec_key is None or idx is None or item is None:
      uwagi.append(f"brak #{stary_nr} (→ #{nowy_nr})")
      continue

    if nowy_nr != stary_nr:
      zajete_sec, _, _ = _znajdz_wpis_po_numerze(stan["wpisy"], nowy_nr)
      if zajete_sec:
        uwagi.append(f"numer #{nowy_nr} zajęty (pominięto {stary_nr})")
        continue

    osoba_wpisu = str(item.get("osoba", "")).strip()
    uid_wpisu = item.get("user_id")
    stary_wpis_kopia = dict(item)

    if nowy_nr != stary_nr:
      tekst_rangi, role_id_rangi, _ = odczytaj_range_manualnie(
          nowy_nr, guild
      )
      dopasowany_key, _ = dopasuj_sekcje_po_widelkach(stan, nowy_nr)
      docelowy_key = dopasowany_key or _znajdz_lub_utworz_range(
          stan,
          role_id=role_id_rangi or 0,
          nazwa="" if role_id_rangi else tekst_rangi,
      )
    else:
      docelowy_key = sec_key

    stan["wpisy"][sec_key].pop(idx)
    stan["wpisy"].setdefault(docelowy_key, []).append({
        "numer": nowy_nr,
        "osoba": osoba_wpisu,
        "user_id": uid_wpisu,
    })
    zmieniono_ok += 1
    cofniecia.append({
        "akcja": "cofnij_przeniesienie",
        "nowy_numer": nowy_nr,
        "stary_sek_key": sec_key,
        "stary_wpis": stary_wpis_kopia,
    })

  for para_dodaj in dodania_lista:
    if len(para_dodaj) < 2:
      continue
    nr_dodaj, osoba_dodaj = (
        str(para_dodaj[0]).strip(),
        str(para_dodaj[1]).strip(),
    )

    zajete_sec, _, _ = _znajdz_wpis_po_numerze(stan["wpisy"], nr_dodaj)
    if zajete_sec:
      uwagi.append(f"numer #{nr_dodaj} zajęty (pominięto +{nr_dodaj})")
      continue

    sek_widelki, _ = dopasuj_sekcje_po_widelkach(stan, nr_dodaj)
    if sek_widelki is None:
      uwagi.append(f"#{nr_dodaj} poza zakresem")
      continue

    dopasowany_dc = znajdz_osobe_na_dc(guild, osoba_dodaj)
    stan["wpisy"].setdefault(sek_widelki, []).append({
        "numer": nr_dodaj,
        "osoba": osoba_dodaj,
        "user_id": dopasowany_dc.id if dopasowany_dc else None,
    })
    dodano_ok += 1
    cofniecia.append({
        "akcja": "usun_nowy",
        "nowy_numer": nr_dodaj,
    })

  podsumowanie = (
      f"usunięto: {usunieto_ok}, zmieniono: {zmieniono_ok}, dodano:"
      f" {dodano_ok}"
      + (f" ({', '.join(uwagi[:5])})" if uwagi else "")
  )
  return podsumowanie, cofniecia


def _cofnij_kroki_w_stanie(stan: dict, cofniecia: list[dict]) -> int:
  cofnieto = 0
  for krok in reversed(cofniecia):
    rodzaj = krok.get("akcja")
    if rodzaj == "usun_nowy":
      nowy_nr = str(krok.get("nowy_numer") or "").strip()
      if nowy_nr:
        s_k, s_i, _ = _znajdz_wpis_po_numerze(stan["wpisy"], nowy_nr)
        if s_k is not None and s_i is not None:
          stan["wpisy"][s_k].pop(s_i)
          cofnieto += 1

    elif rodzaj in ("usun_nowy_i_przywroc_stary", "cofnij_przeniesienie"):
      nowy_nr = str(krok.get("nowy_numer") or "").strip()
      stary_sek_key = str(krok.get("stary_sek_key") or "").strip()
      stary_wpis = krok.get("stary_wpis")
      if nowy_nr:
        s_k, s_i, _ = _znajdz_wpis_po_numerze(stan["wpisy"], nowy_nr)
        if s_k is not None and s_i is not None:
          stan["wpisy"][s_k].pop(s_i)
      if stary_sek_key and isinstance(stary_wpis, dict) and stary_wpis.get("numer"):
        stan["wpisy"].setdefault(stary_sek_key, []).append(stary_wpis)
        cofnieto += 1

    elif rodzaj == "przywroc_wpis":
      sek_key = str(krok.get("sek_key") or "").strip()
      wpis = krok.get("wpis")
      if sek_key and isinstance(wpis, dict) and wpis.get("numer"):
        ist_s, ist_i, _ = _znajdz_wpis_po_numerze(
            stan["wpisy"], str(wpis["numer"])
        )
        if ist_s is not None and ist_i is not None:
          stan["wpisy"][ist_s].pop(ist_i)
        stan["wpisy"].setdefault(sek_key, []).append(wpis)
        cofnieto += 1

  return cofnieto


def parsuj_liste_odznak_z_rangami(tekst: str) -> tuple[list[dict], list[dict]]:
  sekcje_w_kolejnosci: list[dict] = []
  wpisy_w_kolejnosci: list[dict] = []

  biezacy_key: str | None = None
  widziane_klucze: set[str] = set()

  for linia_raw in tekst.splitlines():
    linia = linia_raw.strip()
    if not linia or linia.upper() == "ODZNAKI":
      continue

    match_ranga = re.match(r"^>?\s*<@&(\d{15,22})>", linia)
    if match_ranga:
      role_id = int(match_ranga.group(1))
      key = f"r_{role_id}"

      if key not in widziane_klucze:
        widziane_klucze.add(key)
        sekcje_w_kolejnosci.append({
            "key": key,
            "role_id": role_id,
            "nazwa": "",
        })
      biezacy_key = key
      continue

    match_wpis = re.match(r"^\[?(\d+)\]?\s*[-–—]\s*(.+)$", linia)
    if match_wpis:
      numer = match_wpis.group(1).strip()
      osoba = match_wpis.group(2).strip()
      wpisy_w_kolejnosci.append({
          "key": biezacy_key or "r_1100855989256863764",
          "numer": numer,
          "osoba": osoba,
      })

  return sekcje_w_kolejnosci, wpisy_w_kolejnosci


def parsuj_grupowe_awanse_i_usuniecia(
    tekst: str,
) -> tuple[list[str], list[tuple[str, str]], list[tuple[str, str]]]:
  usuniecia: list[str] = []
  zmiany: list[tuple[str, str]] = []
  dodania: list[tuple[str, str]] = []
  widziane_usuniecia: set[str] = set()
  widziane_dodania: set[str] = set()

  for linia_raw in tekst.splitlines():
    linia = linia_raw.strip()
    if not linia:
      continue

    match_dodaj = re.match(r"^\+\s*\[?(\d+)\]?\s+(.+)$", linia)
    if match_dodaj:
      nr_dodaj = match_dodaj.group(1).strip()
      osoba_dodaj = match_dodaj.group(2).strip()
      if nr_dodaj and osoba_dodaj and nr_dodaj not in widziane_dodania:
        widziane_dodania.add(nr_dodaj)
        dodania.append((nr_dodaj, osoba_dodaj))
      continue

    matches_strzalki = re.findall(
        r"\[?(\d+)\]?\s*(?:→|->|=>|➔|➡|—>|–>)\s*\[?(\d+)\]?", linia
    )
    if matches_strzalki:
      for stary_nr, nowy_nr in matches_strzalki:
        zmiany.append((stary_nr.strip(), nowy_nr.strip()))
      continue

    match_na = re.match(
        r"^\[?(\d+)\]?\s+na\s+\[?(\d+)\]?$", linia, flags=re.IGNORECASE
    )
    if match_na:
      zmiany.append((match_na.group(1).strip(), match_na.group(2).strip()))
      continue

    if re.match(r"^[-–—]\s*\d+", linia):
      bez_prefiksu = re.sub(r"^[-–—]\s*", "", linia)
      for num in re.findall(r"\[?(\d+)\]?", bez_prefiksu):
        czysty_num = num.strip()
        if czysty_num not in widziane_usuniecia:
          widziane_usuniecia.add(czysty_num)
          usuniecia.append(czysty_num)
      continue

  return usuniecia, zmiany, dodania


def _format_podgladu_grupowych_zmian(
    usuniecia: list[str],
    zmiany: list[tuple[str, str]],
    dodania: list[tuple[str, str]],
) -> str:
  linie: list[str] = []
  if usuniecia:
    linie.append("- " + " ".join(usuniecia))
  for stary_nr, nowy_nr in zmiany:
    linie.append(f"[{stary_nr}] → [{nowy_nr}]")
  for nr_dodaj, osoba_dodaj in dodania:
    linie.append(f"+ {nr_dodaj} {osoba_dodaj}")
  return "\n".join(linie) if linie else "Brak zmian"


class PotwierdzZmianeOdznakiView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Potwierdź zmianę w grze",
      style=discord.ButtonStyle.success,
      custom_id="lsc_odznaka_potwierdz_gre_btn",
      emoji="✅",
  )
  async def potwierdz_w_grze(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user) or not isinstance(
        interaction.user, discord.Member
    ):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może potwierdzić wykonanie zmiany w grze.",
          ephemeral=True,
      )
      return
    if not interaction.guild or not interaction.message:
      return

    stan = await wczytaj_stan_odznak_async()
    msg_key = str(interaction.message.id)
    akcja = stan.get("oczekujace", {}).get(msg_key)

    opis_zmiany = (
        str(akcja.get("log_linia") or akcja.get("typ") or "zmiana odznaki")
        if isinstance(akcja, dict)
        else "zmiana odznaki"
    )

    if isinstance(akcja, dict):
      stan.get("oczekujace", {}).pop(msg_key, None)
      await zapisz_stan_odznak_async(stan)

    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "potwierdz_zmiane_w_grze",
        f"Potwierdzono wykonanie w grze: `{opis_zmiany}`",
    )

    await interaction.response.send_message(
        f"✅ Potwierdzono wykonanie zmiany w grze (`{opis_zmiany}`) i usunięto"
        " powiadomienie z kanału potwierdzeń.",
        ephemeral=True,
        allowed_mentions=discord.AllowedMentions.none(),
    )
    try:
      await interaction.message.delete()
    except (discord.NotFound, discord.Forbidden):
      pass

  @discord.ui.button(
      label="Anuluj",
      style=discord.ButtonStyle.danger,
      custom_id="lsc_odznaka_anuluj_gre_btn",
      emoji="✖️",
  )
  async def anuluj_zmiane(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user) or not isinstance(
        interaction.user, discord.Member
    ):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może anulować tę zmianę.",
          ephemeral=True,
      )
      return
    if not interaction.guild or not interaction.message:
      return

    stan = await wczytaj_stan_odznak_async()
    msg_key = str(interaction.message.id)
    akcja = stan.get("oczekujace", {}).get(msg_key)

    cofnieto_liczba = 0
    opis_zmiany = "zmiana odznaki"

    if isinstance(akcja, dict):
      opis_zmiany = str(
          akcja.get("log_linia") or akcja.get("typ") or "zmiana odznaki"
      )
      cofniecia = akcja.get("cofniecia")
      if isinstance(cofniecia, list) and cofniecia:
        cofnieto_liczba = _cofnij_kroki_w_stanie(stan, cofniecia)

      stan.get("oczekujace", {}).pop(msg_key, None)
      await zapisz_stan_odznak_async(stan)
      if cofnieto_liczba > 0:
        await synchronizuj_embed_odznak(interaction.guild, stan)

    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "anuluj_zmiane_odznaki",
        f"Anulowano i cofnięto ({cofnieto_liczba}): `{opis_zmiany}`",
    )

    await interaction.response.send_message(
        f"↩️ Anulowano zmianę (`{opis_zmiany}`), cofnięto wpisy na liście"
        " odznak i usunięto powiadomienie.",
        ephemeral=True,
        allowed_mentions=discord.AllowedMentions.none(),
    )
    try:
      await interaction.message.delete()
    except (discord.NotFound, discord.Forbidden):
      pass


async def _przygotuj_pozycje_kadrowa(
    guild: discord.Guild,
    stan: dict,
    typ: str,
    osoba_tekst: str,
    docelowy_stopien_tekst: str,
    powod: str,
    wykluczone_numery: set[str],
) -> tuple[bool, str, dict | None, str | None]:
  stopien_doc = znajdz_stopien_po_nazwie_lub_kluczu(docelowy_stopien_tekst)
  if not stopien_doc:
    return (
        False,
        (
            f"❌ Nie rozpoznano stopnia docelowego: `{docelowy_stopien_tekst}`."
            " Wybierz stopień z listy podpowiedzi."
        ),
        None,
        None,
    )

  members = wyodrebnij_wielu_czlonkow(osoba_tekst, guild)
  member: discord.Member | None = members[0] if members else None
  osoba_czysta = re.sub(r"<@!?\d{15,22}>", "", osoba_tekst).strip()
  osoba_czysta = re.sub(r"^\s*\[?\d+\]?\s*[-–—]?\s*", "", osoba_czysta).strip()

  if not member and osoba_czysta:
    member = znajdz_osobe_na_dc(guild, osoba_czysta)

  if not osoba_czysta and member:
    osoba_czysta = re.sub(r"^\[[^\]]+\]\s*", "", member.display_name).strip()
  if not osoba_czysta:
    osoba_czysta = "Pracownik"

  obecny_stopien = wykryj_obecny_stopien_czlonka(member)
  stary_stopien_nazwa = (
      str(obecny_stopien["nazwa"]) if obecny_stopien else "Brak"
  )

  stary_numer = ""
  for lista in stan.get("wpisy", {}).values():
    for item in lista:
      if member and item.get("user_id") == member.id:
        stary_numer = str(item.get("numer", "")).strip()
        if not osoba_czysta or osoba_czysta == "Pracownik":
          osoba_czysta = str(item.get("osoba", "")).strip()
        break
      if _normalizuj_nazwe(str(item.get("osoba", ""))) == _normalizuj_nazwe(
          osoba_czysta
      ):
        stary_numer = str(item.get("numer", "")).strip()
        break
    if stary_numer:
      break

  if not stary_numer and member:
    match_nr = re.match(r"^\[(\d+)\]", member.display_name.strip())
    if match_nr:
      stary_numer = match_nr.group(1).strip()

  zmienia_odznake = bool(stopien_doc.get("zmienia_odznake", True))
  nowy_numer = stary_numer
  if zmienia_odznake:
    wolny = znajdz_pierwszy_wolny_numer_w_stopniu(
        stan, stopien_doc, wykluczone_numery=wykluczone_numery
    )
    if not wolny:
      return (
          False,
          (
              f"⚠️ Brak wolnych numerów odznaki w zakresie"
              f" `{stopien_doc['min_nr']}–{stopien_doc['max_nr']}` dla stopnia"
              f" **{stopien_doc['nazwa']}**."
          ),
          None,
          None,
      )
    nowy_numer = wolny
    wykluczone_numery.add(nowy_numer)

  payload = {
      "typ": typ,
      "nowy_stopien_key": stopien_doc["key"],
      "stary_stopien_nazwa": stary_stopien_nazwa,
      "stary_numer": stary_numer,
      "nowy_numer": nowy_numer,
      "osoba": osoba_czysta,
      "user_id": member.id if member else None,
      "powod": czysta_wartosc_kodu(powod),
      "zmienia_odznake": zmienia_odznake,
  }

  ikona_typ = "AWANS" if typ == "awans" else "DEGRAD"
  if not zmienia_odznake:
    linia_podgladu = (
        f"[{ikona_typ}] {osoba_czysta} → {stopien_doc['nazwa']} (odznaka bez"
        f" zmian: [{stary_numer or '-'}])"
    )
  else:
    linia_podgladu = (
        f"[{ikona_typ}] {osoba_czysta} → {stopien_doc['nazwa']}:"
        f" [{stary_numer or '-'}] → [{nowy_numer}]"
    )

  return True, "", payload, linia_podgladu


async def _autocomplete_stopien(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
  norm_current = _normalizuj_nazwe(current)
  wyniki: list[app_commands.Choice[str]] = []
  for s in STOPIE_HIERARCHIA:
    nazwa = str(s["nazwa"])
    key = str(s["key"])
    zakres = f" ({s['min_nr']}–{s['max_nr']})"
    if (
        not norm_current
        or norm_current in _normalizuj_nazwe(nazwa)
        or norm_current in _normalizuj_nazwe(key)
    ):
      wyniki.append(
          app_commands.Choice(name=f"{nazwa}{zakres}"[:100], value=nazwa)
      )
  return wyniki[:25]


# ==============================================================================
# 7. URUCHAMIANIE BOTA I REJESTRACJA PERSISTENT VIEWS + ODTWARZANIE Z SUPABASE
# ==============================================================================
@bot.event
async def on_ready():
  bot.add_view(PanelTworzeniaTicketowView())
  bot.add_view(PanelAkcjiTicketuView())
  bot.add_view(PanelRaportuTicketuView())
  bot.add_view(PanelPlakietekView())
  bot.add_view(CofnijMinusView())
  bot.add_view(PotwierdzPlusInzView())
  bot.add_view(PotwierdzZmianeOdznakiView())

  if not SUPABASE_URL or not SUPABASE_KEY:
    print(
        "❌ BRAK SUPABASE_URL lub SUPABASE_KEY na hostingu! Po restarcie"
        " odznaki będą puste."
    )

  try:
    stan = await wczytaj_stan_odznak_async()
    lacznie_wpisow = sum(len(v) for v in stan.get("wpisy", {}).values())
    print(
        f"Wczytano stan odznak: {lacznie_wpisow} wpisów (Supabase skonfigurowane:"
        f" {bool(SUPABASE_URL and SUPABASE_KEY)})"
    )

    for guild in bot.guilds:
      if lacznie_wpisow > 0 or not stan.get("message_id"):
        await synchronizuj_embed_odznak(guild, stan)

      oczekujace = stan.get("oczekujace", {})
      ch_potw = guild.get_channel(KANAL_POTWIERDZEN_W_GRZE_ID)
      if isinstance(ch_potw, discord.TextChannel) and oczekujace:
        for msg_id_str in list(oczekujace.keys()):
          try:
            m = await ch_potw.fetch_message(int(msg_id_str))
            await m.edit(view=PotwierdzZmianeOdznakiView())
          except discord.NotFound:
            oczekujace.pop(msg_id_str, None)
          except Exception:
            pass
  except Exception as e:
    print(f"Błąd odtwarzania stanu przy starcie: {e}")

  print(f"Zalogowano jako {bot.user} (LSC Kadra, Tickety & Odznaki + Supabase)")
  try:
    for guild in bot.guilds:
      bot.tree.clear_commands(guild=guild)
      await bot.tree.sync(guild=guild)

    synced = await bot.tree.sync()
    print(f"Zsynchronizowano {len(synced)} komend ukośnika.")
  except Exception as e:
    print(f"Błąd synchronizacji komend: {e}")


# ==============================================================================
# 8. KOMENDY: PLUSY, MINUSY, POCHWAŁY + AWANSE/DEGRADY/ZWOLNIENIA + TICKETY + ODZNAKI
# ==============================================================================
@bot.tree.command(
    name="awans",
    description="[Zarząd] Awansuj pracownika na wskazany stopień",
)
@app_commands.describe(
    osoba="Pracownik (ping, ID lub imię i nazwisko)",
    stopien="Wybierz nowy stopień z listy",
    powod="Powód awansu",
)
@app_commands.autocomplete(stopien=_autocomplete_stopien)
async def awans_cmd(
    interaction: discord.Interaction,
    osoba: str,
    stopien: str,
    powod: str = "Brak",
):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może używać komendy `/awans`.", ephemeral=True
    )
    return
  if not interaction.guild:
    return

  await interaction.response.defer(ephemeral=True)

  stan = await wczytaj_stan_odznak_async()
  ok, err, payload, linia_podgladu = await _przygotuj_pozycje_kadrowa(
      guild=interaction.guild,
      stan=stan,
      typ="awans",
      osoba_tekst=osoba,
      docelowy_stopien_tekst=stopien,
      powod=powod,
      wykluczone_numery=set(),
  )
  if not ok or not payload or not linia_podgladu:
    await interaction.followup.send(err, ephemeral=True)
    return

  skrot_log, linia_awanse, _, _ = (
      await zastosuj_zmiane_kadrowa_bez_listy_odznak(
          interaction.guild, payload, interaction.user
      )
  )

  wyslano_potw = False
  if payload.get("zmienia_odznake") and payload.get("nowy_numer"):
    _, cofniecia_poz = _zastosuj_pozycje_kadrowe_w_stanie(
        interaction.guild, stan, [payload]
    )
    await zapisz_stan_odznak_async(stan)
    await synchronizuj_embed_odznak(interaction.guild, stan)

    blok_odz = (
        f"[{payload.get('stary_numer') or '-'}] → [{payload['nowy_numer']}]"
        f" {payload['osoba']}"
    )
    wyslano_potw = await wyslij_oczekujaca_zmiane_odznaki(
        interaction.guild,
        stan,
        tytul_akcji="AWANS — ZMIANA ODZNAKI",
        blok_zmian=blok_odz,
        wywolujacy=interaction.user,
        akcja_payload={
            "typ": "zmiana_kadrowa_lista",
            "log_linia": blok_odz,
            "cofniecia": cofniecia_poz,
        },
        kolor=KOLOR_LSC_ZIELONY,
    )

  embed_aw = zbuduj_embed_zmiany_kadrowej(
      tytul_embeda="🔧 LSC 🔧 | OsloRP × AWANSE / DEGRADY",
      linie_awanse=[linia_awanse],
      zatwierdzil=interaction.user,
      kolor=KOLOR_LSC_ZIELONY,
  )
  ghost_ping = (
      f"<@{payload['user_id']}>" if payload.get("user_id") else None
  )
  await wyslij_do_kanalu_awansow(
      interaction.guild, embed_aw, ghost_ping_content=ghost_ping
  )

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "awans",
      f"`{linia_podgladu}` | `{skrot_log}`",
  )
  info_odz = (
      "• Zaktualizowano listę odznak i wysłano potwierdzenie na kanał"
      " zmian w grze."
      if wyslano_potw
      else "• Odznaka bez zmian na liście."
  )
  await interaction.followup.send(
      f"✅ Wykonano: `{linia_podgladu}`\n• Zaktualizowano rolę, nick,"
      f" ticket i kanał awansów/degradów.\n{info_odz}",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="degrad",
    description="[Zarząd] Zdegraduj pracownika na wskazany stopień",
)
@app_commands.describe(
    osoba="Pracownik (ping, ID lub imię i nazwisko)",
    stopien="Wybierz docelowy stopień z listy",
    powod="Powód degradu",
)
@app_commands.autocomplete(stopien=_autocomplete_stopien)
async def degrad_cmd(
    interaction: discord.Interaction,
    osoba: str,
    stopien: str,
    powod: str = "Brak",
):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może używać komendy `/degrad`.", ephemeral=True
    )
    return
  if not interaction.guild:
    return

  await interaction.response.defer(ephemeral=True)

  stan = await wczytaj_stan_odznak_async()
  ok, err, payload, linia_podgladu = await _przygotuj_pozycje_kadrowa(
      guild=interaction.guild,
      stan=stan,
      typ="degrad",
      osoba_tekst=osoba,
      docelowy_stopien_tekst=stopien,
      powod=powod,
      wykluczone_numery=set(),
  )
  if not ok or not payload or not linia_podgladu:
    await interaction.followup.send(err, ephemeral=True)
    return

  skrot_log, linia_awanse, _, _ = (
      await zastosuj_zmiane_kadrowa_bez_listy_odznak(
          interaction.guild, payload, interaction.user
      )
  )

  wyslano_potw = False
  if payload.get("zmienia_odznake") and payload.get("nowy_numer"):
    _, cofniecia_poz = _zastosuj_pozycje_kadrowe_w_stanie(
        interaction.guild, stan, [payload]
    )
    await zapisz_stan_odznak_async(stan)
    await synchronizuj_embed_odznak(interaction.guild, stan)

    blok_odz = (
        f"[{payload.get('stary_numer') or '-'}] → [{payload['nowy_numer']}]"
        f" {payload['osoba']}"
    )
    wyslano_potw = await wyslij_oczekujaca_zmiane_odznaki(
        interaction.guild,
        stan,
        tytul_akcji="DEGRAD — ZMIANA ODZNAKI",
        blok_zmian=blok_odz,
        wywolujacy=interaction.user,
        akcja_payload={
            "typ": "zmiana_kadrowa_lista",
            "log_linia": blok_odz,
            "cofniecia": cofniecia_poz,
        },
        kolor=KOLOR_LSC_CZERWONY,
    )

  embed_aw = zbuduj_embed_zmiany_kadrowej(
      tytul_embeda="🔧 LSC 🔧 | OsloRP × AWANSE / DEGRADY",
      linie_awanse=[linia_awanse],
      zatwierdzil=interaction.user,
      kolor=KOLOR_LSC_CZERWONY,
  )
  ghost_ping = (
      f"<@{payload['user_id']}>" if payload.get("user_id") else None
  )
  await wyslij_do_kanalu_awansow(
      interaction.guild, embed_aw, ghost_ping_content=ghost_ping
  )

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "degrad",
      f"`{linia_podgladu}` | `{skrot_log}`",
  )
  info_odz = (
      "• Zaktualizowano listę odznak i wysłano potwierdzenie na kanał"
      " zmian w grze."
      if wyslano_potw
      else "• Odznaka bez zmian na liście."
  )
  await interaction.followup.send(
      f"✅ Wykonano: `{linia_podgladu}`\n• Zaktualizowano rolę, nick,"
      f" ticket i kanał awansów/degradów.\n{info_odz}",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="zwolnienie",
    description=(
        "[Zarząd] Zwolnij wskazaną osobę lub twórcę ticketu z LSC i usuń"
        " odznaki"
    ),
)
@app_commands.describe(
    osoba=(
        "Osoba do zwolnienia (opcjonalnie — jeśli puste, bot szuka autora"
        " ticketu)"
    ),
    powod="Powód zwolnienia",
)
async def zwolnienie_cmd(
    interaction: discord.Interaction,
    osoba: discord.Member | None = None,
    powod: str = "Zwolnienie z LSC",
):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może używać komendy `/zwolnienie`.",
        ephemeral=True,
    )
    return
  if not interaction.guild:
    return

  target: discord.Member | None = osoba
  ticket_do_usuniecia: discord.TextChannel | discord.Thread | None = None

  if (
      target is None
      and isinstance(interaction.channel, (discord.TextChannel, discord.Thread))
  ):
    target = await znajdz_autora_ticketu(interaction.channel, None)
    ticket_do_usuniecia = interaction.channel
  elif target is not None and isinstance(
      interaction.channel, (discord.TextChannel, discord.Thread)
  ):
    autor_kanalu = await znajdz_autora_ticketu(interaction.channel, None)
    if autor_kanalu and autor_kanalu.id == target.id:
      ticket_do_usuniecia = interaction.channel

  if ticket_do_usuniecia is None and target is not None:
    ticket_do_usuniecia = await znajdz_ticket_pracownika(
        interaction.guild, target, target.display_name
    )

  if not target:
    await interaction.response.send_message(
        "❌ Wybierz **osobę** w opcji komendy albo wpisz `/zwolnienie` na"
        " kanale ticketu z rozpoznanym autorem.",
        ephemeral=True,
    )
    return

  powod_czysty = czysta_wartosc_kodu(powod)
  autor_nazwa = target.display_name
  autor_id = target.id
  nazwa_kanalu = (
      ticket_do_usuniecia.name if ticket_do_usuniecia else "brak ticketu"
  )

  stan = await wczytaj_stan_odznak_async()
  usuniete_wpisy_zwolnienie: list[tuple[str, dict]] = []
  for sec_key, lista in list(stan.get("wpisy", {}).items()):
    nowa_lista = []
    for w in lista:
      if w.get("user_id") == autor_id or _normalizuj_nazwe(
          str(w.get("osoba", ""))
      ) == _normalizuj_nazwe(autor_nazwa):
        usuniete_wpisy_zwolnienie.append((sec_key, dict(w)))
      else:
        nowa_lista.append(w)
    if len(nowa_lista) != len(lista):
      stan["wpisy"][sec_key] = nowa_lista

  wyslano_potw_odznaki = False
  if usuniete_wpisy_zwolnienie:
    await zapisz_stan_odznak_async(stan)
    await synchronizuj_embed_odznak(interaction.guild, stan)

    linie_usuniec = [
        f"- {wp['numer']} {wp['osoba']}" for _, wp in usuniete_wpisy_zwolnienie
    ]
    cofniecia_zwolnienie = [
        {
            "akcja": "przywroc_wpis",
            "sek_key": s_key,
            "wpis": wp,
        }
        for s_key, wp in usuniete_wpisy_zwolnienie
    ]
    wyslano_potw_odznaki = await wyslij_oczekujaca_zmiane_odznaki(
        interaction.guild,
        stan,
        tytul_akcji="USUNIĘCIE ODZNAKI (ZWOLNIENIE)",
        blok_zmian="\n".join(linie_usuniec),
        wywolujacy=interaction.user,
        akcja_payload={
            "typ": "usun_zwolnienie",
            "log_linia": ", ".join(linie_usuniec),
            "cofniecia": cofniecia_zwolnienie,
        },
        kolor=KOLOR_LSC_CZERWONY,
    )

  kick_info = ""
  try:
    await target.kick(
        reason=(
            f"Zwolnienie LSC ({powod_czysty}) przez"
            f" {interaction.user.display_name}"
        )
    )
    kick_info = f"Wyrzucono z Discorda: **{autor_nazwa}** (`{autor_id}`)"
  except discord.Forbidden:
    kick_info = (
        f"⚠️ Nie udało się wyrzucić **{autor_nazwa}** z Discorda (brak"
        " uprawnień)."
    )

  pierwszy_nr_zwolnienia = (
      str(usuniete_wpisy_zwolnienie[0][1].get("numer") or "")
      if usuniete_wpisy_zwolnienie
      else None
  )
  wpis_zwolnienia_format = format_wpis_loty_zwolnienie(
      tytul_akcji="Zwolnienie",
      member=target,
      nazwa_osoby=autor_nazwa,
      user_id=autor_id,
      numer_odznaki=pierwszy_nr_zwolnienia,
      powod=powod_czysty,
  )

  embed_lot = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × LOTY / ZWOLNIENIA",
      description=(
          "🚪 **ZWOLNIENIA Z LSC**\n"
          f"{LINIA_SZEROKA}\n"
          f"{wpis_zwolnienia_format}\n\n"
          "📋 **DODATKOWE INFORMACJE**\n"
          f"{LINIA_SZEROKA}\n"
          f"👑 · **Wykonał:** {format_tylko_ping(interaction.user)}"
      ),
      color=KOLOR_LSC_CZERWONY,
      timestamp=datetime.now(timezone.utc),
  )
  embed_lot.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × Awanse i Degrady")
  await wyslij_do_kanalu_awansow(
      interaction.guild, embed_lot, ghost_ping_content=f"<@{autor_id}>"
  )

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "zwolnienie",
      f"{kick_info} | Ticket: `#{nazwa_kanalu}` | Powód: `{powod_czysty}`"
      f" | Potw. odznaki: `{wyslano_potw_odznaki}`",
  )

  info_odznaka = (
      "\n🏷️ Usunięto odznakę z listy i wysłano potwierdzenie na kanał zmian"
      " w grze."
      if wyslano_potw_odznaki
      else ""
  )
  info_ticket = (
      f"\n🗑️ Usuwam ticket `#{nazwa_kanalu}` za 2 sekundy..."
      if ticket_do_usuniecia
      else ""
  )
  await interaction.response.send_message(
      f"✅ {kick_info}{info_odznaka}{info_ticket}",
      ephemeral=True,
  )

  if ticket_do_usuniecia:
    kan_ref = ticket_do_usuniecia

    async def _usun_po_chwili():
      await asyncio.sleep(2)
      try:
        await usun_ticket(kan_ref, interaction.user, 
            reason=(
                f"Zwolnienie {autor_nazwa} przez"
                f" {interaction.user.display_name}"
            )
        )
      except Exception:
        pass

    asyncio.create_task(_usun_po_chwili())


@bot.tree.command(
    name="podsumowanie",
    description="[Zarząd] Niedzielne podsumowanie: Awanse, Degrady i Loty",
)
@app_commands.describe(
    awanse="Wklej pingi osób do awansu o 1 rangę wyżej (np. @osoba1 @osoba2)",
    degrady="Wklej pingi osób do degradu o 1 rangę niżej (np. @osoba3 @osoba4)",
    loty="Wklej pingi osób do wyrzucenia (np. @osoba5 @osoba6)",
)
async def podsumowanie_cmd(
    interaction: discord.Interaction,
    awanse: str | None = None,
    degrady: str | None = None,
    loty: str | None = None,
):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może używać komendy `/podsumowanie`.",
        ephemeral=True,
    )
    return
  if not interaction.guild:
    return

  if (
      not (awanse and awanse.strip())
      and not (degrady and degrady.strip())
      and not (loty and loty.strip())
  ):
    await interaction.response.send_message(
        "❌ Wypełnij przynajmniej jedno z pól: **awanse**, **degrady** lub"
        " **loty**.",
        ephemeral=True,
    )
    return

  await interaction.response.defer(ephemeral=True)

  stan = await wczytaj_stan_odznak_async()
  wykluczone_numery: set[str] = set()
  linie_podsum_awanse: list[str] = []
  linie_podsum_degrady: list[str] = []
  linie_podsum_loty: list[str] = []
  loty_wykonane_count = 0
  loty_pingi_id: list[int] = []
  bledy: list[str] = []
  pozycje_do_odznak: list[dict] = []
  linie_podgladu_odznak: list[str] = []
  usuniete_wpisy_loty: list[tuple[str, dict]] = []
  pingowane_id: list[int] = []
  zmiany_kadrowe_liczba = 0
  zmieniono_stan_odznak = False

  if awanse and awanse.strip():
    members_awans = wyodrebnij_wielu_czlonkow(awanse, interaction.guild)
    if not members_awans:
      bledy.append("⚠️ Nie znaleziono żadnych osób w polu **awanse**.")
    for member in members_awans:
      obecny_stopien = wykryj_obecny_stopien_czlonka(member)
      docelowy_stopien = pobierz_sasiedni_stopien(obecny_stopien, kierunek=1)
      if not docelowy_stopien:
        obecna_nazwa = (
            obecny_stopien["nazwa"] if obecny_stopien else "Brak roli stopnia"
        )
        bledy.append(
            f"⚠️ **{member.display_name}** ({obecna_nazwa}) — brak stopnia"
            " wyżej w hierarchii."
        )
        continue

      ok_p, err_p, payload_p, linia_pod = await _przygotuj_pozycje_kadrowa(
          guild=interaction.guild,
          stan=stan,
          typ="awans",
          osoba_tekst=str(member.id),
          docelowy_stopien_tekst=str(docelowy_stopien["nazwa"]),
          powod="Podsumowanie niedzielne",
          wykluczone_numery=wykluczone_numery,
      )
      if not ok_p or not payload_p:
        bledy.append(err_p or f"❌ Błąd przy awansie **{member.display_name}**")
        continue

      _, _, linia_podsum, _ = await zastosuj_zmiane_kadrowa_bez_listy_odznak(
          interaction.guild, payload_p, interaction.user
      )
      linie_podsum_awanse.append(linia_podsum)
      zmiany_kadrowe_liczba += 1
      if payload_p.get("user_id"):
        pingowane_id.append(int(payload_p["user_id"]))
      if payload_p.get("zmienia_odznake") and payload_p.get("nowy_numer"):
        pozycje_do_odznak.append(payload_p)
        if linia_pod:
          linie_podgladu_odznak.append(linia_pod)
      await asyncio.sleep(0.35)

  if degrady and degrady.strip():
    members_degrad = wyodrebnij_wielu_czlonkow(degrady, interaction.guild)
    if not members_degrad:
      bledy.append("⚠️ Nie znaleziono żadnych osób w polu **degrady**.")
    for member in members_degrad:
      obecny_stopien = wykryj_obecny_stopien_czlonka(member)
      docelowy_stopien = pobierz_sasiedni_stopien(obecny_stopien, kierunek=-1)
      if not docelowy_stopien:
        obecna_nazwa = (
            obecny_stopien["nazwa"] if obecny_stopien else "Brak roli stopnia"
        )
        bledy.append(
            f"⚠️ **{member.display_name}** ({obecna_nazwa}) — brak stopnia"
            " niżej w hierarchii."
        )
        continue

      ok_p, err_p, payload_p, linia_pod = await _przygotuj_pozycje_kadrowa(
          guild=interaction.guild,
          stan=stan,
          typ="degrad",
          osoba_tekst=str(member.id),
          docelowy_stopien_tekst=str(docelowy_stopien["nazwa"]),
          powod="Podsumowanie niedzielne",
          wykluczone_numery=wykluczone_numery,
      )
      if not ok_p or not payload_p:
        bledy.append(err_p or f"❌ Błąd przy degradzie **{member.display_name}**")
        continue

      _, _, linia_podsum, _ = await zastosuj_zmiane_kadrowa_bez_listy_odznak(
          interaction.guild, payload_p, interaction.user
      )
      linie_podsum_degrady.append(linia_podsum)
      zmiany_kadrowe_liczba += 1
      if payload_p.get("user_id"):
        pingowane_id.append(int(payload_p["user_id"]))
      if payload_p.get("zmienia_odznake") and payload_p.get("nowy_numer"):
        pozycje_do_odznak.append(payload_p)
        if linia_pod:
          linie_podgladu_odznak.append(linia_pod)
      await asyncio.sleep(0.35)

  if loty and loty.strip():
    members_lot = wyodrebnij_wielu_czlonkow(loty, interaction.guild)
    if not members_lot:
      bledy.append("⚠️ Nie znaleziono żadnych osób w polu **loty**.")
    for czlonek_lot in members_lot:
      nazwa_lot = czlonek_lot.display_name
      czysty_lot = nazwa_lot.replace("`", "'").replace("*", "").strip()
      id_lot = czlonek_lot.id
      ticket_lot = await znajdz_ticket_pracownika(
          interaction.guild, czlonek_lot, nazwa_lot
      )

      nr_lot_odznaki: str | None = None
      for sec_key, wp_lista in list(stan.get("wpisy", {}).items()):
        nowa_wp = []
        for w in wp_lista:
          if w.get("user_id") == id_lot or _normalizuj_nazwe(
              str(w.get("osoba", ""))
          ) == _normalizuj_nazwe(nazwa_lot):
            usuniete_wpisy_loty.append((sec_key, dict(w)))
            if not nr_lot_odznaki:
              nr_lot_odznaki = str(w.get("numer") or "")
          else:
            nowa_wp.append(w)
        if len(nowa_wp) != len(wp_lista):
          stan["wpisy"][sec_key] = nowa_wp
          zmieniono_stan_odznak = True

      if ticket_lot:
        try:
          await usun_ticket(ticket_lot, interaction.user, 
              reason=f"Lota ({nazwa_lot}) — podsumowanie"
          )
          await asyncio.sleep(0.35)
        except Exception:
          bledy.append(
              f"⚠️ Nie udało się usunąć ticketu dla **{nazwa_lot}**"
          )

      try:
        await czlonek_lot.kick(
            reason=(
                f"Podsumowanie LSC (lota) — {interaction.user.display_name}"
            )
        )
        loty_pingi_id.append(id_lot)
        loty_wykonane_count += 1
        odznaka_lot_txt = (
            f"Odznaka [{nr_lot_odznaki}]"
            if nr_lot_odznaki
            else "Odznaka brak"
        )
        linie_podsum_loty.append(
            f"- {czlonek_lot.mention} ({czysty_lot})\n"
            f"- {odznaka_lot_txt}\n"
            f"- Powód: Podsumowanie niedzielne"
        )
      except discord.Forbidden:
        bledy.append(
            f"⚠️ Brak uprawnień bota do wyrzucenia **{nazwa_lot}** z DC"
        )

  cofniecia_podsumowanie: list[dict] = []
  if pozycje_do_odznak:
    _, cofniecia_podsumowanie = _zastosuj_pozycje_kadrowe_w_stanie(
        interaction.guild, stan, pozycje_do_odznak
    )
    zmieniono_stan_odznak = True

  if zmieniono_stan_odznak:
    await zapisz_stan_odznak_async(stan)
    await synchronizuj_embed_odznak(interaction.guild, stan)

  wyslano_potw_odznak = False
  if pozycje_do_odznak:
    wyslano_potw_odznak = await wyslij_oczekujaca_zmiane_odznaki(
        interaction.guild,
        stan,
        tytul_akcji="PODSUMOWANIE — ZMIANY ODZNAK",
        blok_zmian="\n".join(linie_podgladu_odznak),
        wywolujacy=interaction.user,
        akcja_payload={
            "typ": "zmiana_kadrowa_lista",
            "log_linia": f"podsumowanie ({len(pozycje_do_odznak)} zmian)",
            "cofniecia": cofniecia_podsumowanie,
        },
        kolor=KOLOR_LSC_NIEBIESKI,
    )

  wyslano_potw_loty = False
  if usuniete_wpisy_loty:
    linie_usuniec_loty = [
        f"- {wp['numer']} {wp['osoba']}" for _, wp in usuniete_wpisy_loty
    ]
    cofniecia_loty = [
        {
            "akcja": "przywroc_wpis",
            "sek_key": s_key,
            "wpis": wp,
        }
        for s_key, wp in usuniete_wpisy_loty
    ]
    wyslano_potw_loty = await wyslij_oczekujaca_zmiane_odznaki(
        interaction.guild,
        stan,
        tytul_akcji="USUNIĘCIE ODZNAKI (LOTY — PODSUMOWANIE)",
        blok_zmian="\n".join(linie_usuniec_loty),
        wywolujacy=interaction.user,
        akcja_payload={
            "typ": "usun_loty_podsumowanie",
            "log_linia": ", ".join(linie_usuniec_loty),
            "cofniecia": cofniecia_loty,
        },
        kolor=KOLOR_LSC_CZERWONY,
    )

  if linie_podsum_awanse or linie_podsum_degrady or linie_podsum_loty:
    embed_podsum = zbuduj_embed_podsumowania_kadrowego(
        linie_awanse=linie_podsum_awanse,
        linie_degrady=linie_podsum_degrady,
        linie_loty=linie_podsum_loty,
        zatwierdzil=interaction.user,
    )
    wszystkie_pingi_id: list[int] = []
    for uid in pingowane_id + loty_pingi_id:
      if uid not in wszystkie_pingi_id:
        wszystkie_pingi_id.append(uid)
    await wyslij_do_kanalu_awansow(
        interaction.guild,
        embed_podsum,
        ghost_ping_content=zbuduj_pingi_z_id(wszystkie_pingi_id),
    )

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "podsumowanie",
      (
          f"Zmiany kadrowe: `{zmiany_kadrowe_liczba}` | Loty:"
          f" `{loty_wykonane_count}` | Potwierdzenie odznak:"
          f" `{wyslano_potw_odznak}` | Potw. usunięć (loty):"
          f" `{wyslano_potw_loty}` | Błędy: `{len(bledy)}`"
      ),
  )

  raport_txt = (
      f"✅ Wykonano **{zmiany_kadrowe_liczba}** zmian kadrowych oraz"
      f" **{loty_wykonane_count}** lotów."
  )
  if wyslano_potw_odznak:
    raport_txt += (
        f"\n• Zaktualizowano listę odznak ({len(pozycje_do_odznak)}) i"
        " wysłano potwierdzenie na kanał zmian w grze."
    )
  if wyslano_potw_loty:
    raport_txt += (
        f"\n• Usunięto odznaki lotów ({len(usuniete_wpisy_loty)}) i wysłano"
        " potwierdzenie na kanał zmian w grze."
    )
  if bledy:
    raport_txt += "\n\n" + "\n".join(bledy)

  await interaction.followup.send(
      raport_txt,
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="plus",
    description=(
        "[Kadra LSC] Nadaj plusy (dla Inż. wymaga zatwierdzenia Zarządu)"
    ),
)
@app_commands.describe(
    osoba="Pracownik, któremu nadajesz plusy",
    powod="Powód przyznania plusów",
    ilosc="Liczba plusów do nadania (domyślnie 1)",
)
async def plus_cmd(
    interaction: discord.Interaction,
    osoba: discord.Member,
    powod: str,
    ilosc: app_commands.Range[int, 1, 20] = 1,
):
  if not czy_kadra_pmp(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień do nadawania plusów.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  powod_czysty = czysta_wartosc_kodu(powod)
  osoba_info = format_ping_i_nick(osoba)
  nadajacy_ping = format_tylko_ping(interaction.user)
  ghost_ping = zbuduj_pingi_pracownikow([osoba])

  if czy_tylko_inzynier(interaction.user):
    obecny_stan = sprawdz_obecny_poziom_plusa(osoba)
    if obecny_stan >= 20:
      await interaction.response.send_message(
          f"⚠️ Nie wysłano wniosku dla {osoba_info}: **Limit 20/20 plusów"
          " osiągnięty** (`20/20`).",
          ephemeral=True,
      )
      return

    przewidywany_stan = min(20, obecny_stan + ilosc)
    opis = (
        "👤 **INFORMACJE O PRACOWNIKU**\n"
        f"{LINIA_SZEROKA}\n"
        f"🪪 · **Pracownik:** {osoba_info}\n"
        f"➕ · **Wnioskowane Plusy:** `{ilosc}`\n"
        f"⭐ · **Aktualny Stan Plusów:** `{obecny_stan}/20` →"
        f" `{przewidywany_stan}/20`\n"
        f"📝 · **Powód Nadania:** **{powod_czysty}**\n"
        "⏳ · **Status:** **Oczekuje na zatwierdzenie Zarządu**\n\n"
        "📋 **DODATKOWE INFORMACJE**\n"
        f"{LINIA_SZEROKA}\n"
        f"🔧 · **Wypisał (Inż.):** {nadajacy_ping}"
    )
    embed = discord.Embed(
        title="🔧 LSC 🔧 | OsloRP × PLUSY (DO ZATWIERDZENIA)",
        description=opis,
        color=KOLOR_LSC_ZLOTO,
        timestamp=datetime.now(timezone.utc),
    )
    embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

    await wyslij_do_kanalu_pmp(
        interaction.guild,
        embed=embed,
        ghost_ping_content=ghost_ping,
        view=PotwierdzPlusInzView([osoba.id], ilosc_plusow=ilosc),
    )
    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "plus (oczekuje na Zarząd)",
        f"Osoba: {osoba_info} | Ilość: `+{ilosc}` | Aktualny stan:"
        f" `{obecny_stan}/20` | Powód: `{powod_czysty}`",
    )
    await interaction.response.send_message(
        f"⏳ Wysłano propozycję `+{ilosc}` plusów dla {osoba_info} — **czeka"
        " na potwierdzenie Zarządu**.",
        ephemeral=True,
    )
    return

  ok, stan, dodano_faktycznie, status = await nadaj_plusy_pracownikowi(
      interaction.guild, osoba, interaction.user, ilosc=ilosc
  )

  if not ok:
    await interaction.response.send_message(
        f"⚠️ Nie przyznano plusów dla {osoba_info}: **{status}**"
        f" (`{stan}/20`).",
        ephemeral=True,
    )
    return

  opis = (
      "👤 **INFORMACJE O PRACOWNIKU**\n"
      f"{LINIA_SZEROKA}\n"
      f"🪪 · **Pracownik:** {osoba_info}\n"
      f"➕ · **Nadano Plusów:** `{dodano_faktycznie}`\n"
      f"⭐ · **Aktualny Stan Plusów:** `{stan}/20`\n"
      f"📝 · **Powód Nadania:** **{powod_czysty}**\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      f"{LINIA_SZEROKA}\n"
      f"👑 · **Przyznał:** {nadajacy_ping}"
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × PLUSY",
      description=opis,
      color=KOLOR_LSC_ZIELONY,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await wyslij_do_kanalu_pmp(
      interaction.guild, embed=embed, ghost_ping_content=ghost_ping
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "plus",
      f"Osoba: {osoba_info} | Dodano: `+{dodano_faktycznie}` | Stan:"
      f" `{stan}/20` | Powód: `{powod_czysty}`",
  )
  await interaction.response.send_message(
      f"✅ Przyznano `+{dodano_faktycznie}` plusów dla {osoba_info}"
      f" (`{stan}/20`).",
      ephemeral=True,
  )


@bot.tree.command(
    name="plusy",
    description=(
        "[Kadra LSC] Nadaj plusy wielu osobom naraz (dla Inż. wymaga Zarządu)"
    ),
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób, np. @osoba1 @osoba2 @osoba3",
    powod="Wspólny powód przyznania plusów",
    ilosc="Liczba plusów na osobę (domyślnie 1)",
)
async def plusy_cmd(
    interaction: discord.Interaction,
    osoby: str,
    powod: str,
    ilosc: app_commands.Range[int, 1, 20] = 1,
):
  if not czy_kadra_pmp(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień do nadawania plusów.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  members = wyodrebnij_wielu_czlonkow(osoby, interaction.guild)
  if not members:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych osób. Wklej pingi `@osoba` lub ID.",
        ephemeral=True,
    )
    return

  powod_czysty = czysta_wartosc_kodu(powod)
  nadajacy_ping = format_tylko_ping(interaction.user)

  if czy_tylko_inzynier(interaction.user):
    kandydaci: list[str] = []
    kandydaci_members: list[discord.Member] = []
    kandydaci_id: list[int] = []
    pominieti: list[str] = []

    for m in members:
      obecny_stan = sprawdz_obecny_poziom_plusa(m)
      if obecny_stan >= 20:
        pominieti.append(
            f"• {format_ping_i_nick(m)} (Limit 20/20 plusów osiągnięty)"
        )
      else:
        przewidywany = min(20, obecny_stan + ilosc)
        kandydaci_members.append(m)
        kandydaci_id.append(m.id)
        kandydaci.append(
            f"⭐ · {format_ping_i_nick(m)} — stan: `{obecny_stan}/20` →"
            f" `{przewidywany}/20`"
        )

    if not kandydaci:
      await interaction.response.send_message(
          "⚠️ Nikomu nie wysłano wniosku o plusy:\n" + "\n".join(pominieti),
          ephemeral=True,
      )
      return

    opis = (
        "👥 **INFORMACJE O PRACOWNIKACH**\n"
        f"{LINIA_SZEROKA}\n"
        f"➕ · **Plusy / osoba:** `{ilosc}`\n"
        f"📝 · **Powód Nadania:** **{powod_czysty}**\n"
        "⏳ · **Status:** **Oczekuje na zatwierdzenie Zarządu**\n\n"
        + "\n".join(kandydaci)
        + "\n\n"
        "📋 **DODATKOWE INFORMACJE**\n"
        f"{LINIA_SZEROKA}\n"
        f"🔧 · **Wypisał (Inż.):** {nadajacy_ping}"
    )
    embed = discord.Embed(
        title="🔧 LSC 🔧 | OsloRP × PLUSY GRUPOWE (DO ZATWIERDZENIA)",
        description=opis,
        color=KOLOR_LSC_ZLOTO,
        timestamp=datetime.now(timezone.utc),
    )
    embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

    await wyslij_do_kanalu_pmp(
        interaction.guild,
        embed=embed,
        ghost_ping_content=zbuduj_pingi_pracownikow(kandydaci_members),
        view=PotwierdzPlusInzView(kandydaci_id, ilosc_plusow=ilosc),
    )
    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "plusy (oczekuje na Zarząd)",
        f"Wniosek dla {len(kandydaci)} os. (po +{ilosc}) | Powód:"
        f" `{powod_czysty}`",
    )

    info_dod = (
        "\n⚠️ Pominięto:\n" + "\n".join(pominieti) if pominieti else ""
    )
    await interaction.response.send_message(
        f"⏳ Wysłano wniosek o `+{ilosc}` plusów dla **{len(kandydaci)}**"
        f" osób — **czeka na potwierdzenie Zarządu**.{info_dod}",
        ephemeral=True,
    )
    return

  przyznani: list[str] = []
  przyznani_members: list[discord.Member] = []
  pominieti_zarzad: list[str] = []

  for m in members:
    ok, stan, dodano_faktycznie, status = await nadaj_plusy_pracownikowi(
        interaction.guild, m, interaction.user, ilosc=ilosc
    )
    if ok:
      przyznani_members.append(m)
      przyznani.append(
          f"⭐ · {format_ping_i_nick(m)} (+`{dodano_faktycznie}`) — stan:"
          f" `{stan}/20`"
      )
    else:
      pominieti_zarzad.append(
          f"• {format_ping_i_nick(m)} ({status} — `{stan}/20`)"
      )

  if not przyznani:
    await interaction.response.send_message(
        "⚠️ Nikomu nie przyznano plusów:\n" + "\n".join(pominieti_zarzad),
        ephemeral=True,
    )
    return

  opis = (
      "👥 **INFORMACJE O PRACOWNIKACH**\n"
      f"{LINIA_SZEROKA}\n"
      f"➕ · **Plusy / osoba:** `{ilosc}`\n"
      f"📝 · **Powód Nadania:** **{powod_czysty}**\n\n"
      + "\n".join(przyznani)
      + "\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      f"{LINIA_SZEROKA}\n"
      f"👑 · **Przyznał:** {nadajacy_ping}"
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × PLUSY GRUPOWE",
      description=opis,
      color=KOLOR_LSC_ZIELONY,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await wyslij_do_kanalu_pmp(
      interaction.guild,
      embed=embed,
      ghost_ping_content=zbuduj_pingi_pracownikow(przyznani_members),
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "plusy",
      f"Przyznano dla {len(przyznani)} os. (po +{ilosc}) | Powód:"
      f" `{powod_czysty}`",
  )

  info_dod = (
      "\n⚠️ Pominięto:\n" + "\n".join(pominieti_zarzad)
      if pominieti_zarzad
      else ""
  )
  await interaction.response.send_message(
      f"✅ Wysłano plusy dla **{len(przyznani)}** osób.{info_dod}",
      ephemeral=True,
  )


@bot.tree.command(
    name="minus",
    description="[Kadra LSC] Nadaj progi minusów (1/3, 2/3, 3/3)",
)
@app_commands.describe(
    osoba="Pracownik, któremu nadajesz minusy",
    powod="Powód przyznania minusów",
    ilosc="Liczba progów minusów do nadania (domyślnie 1)",
)
async def minus_cmd(
    interaction: discord.Interaction,
    osoba: discord.Member,
    powod: str,
    ilosc: app_commands.Range[int, 1, 3] = 1,
):
  if not czy_kadra_pmp(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień do nadawania minusów.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  (
      ok,
      poziom,
      etykieta,
      dodano_faktycznie,
      status,
  ) = await nadaj_minusy_pracownikowi(
      interaction.guild, osoba, interaction.user, ilosc=ilosc
  )
  powod_czysty = czysta_wartosc_kodu(powod)
  osoba_info = format_ping_i_nick(osoba)
  nadajacy_ping = format_tylko_ping(interaction.user)

  if not ok:
    await interaction.response.send_message(
        f"⚠️ Nie przyznano minusów dla {osoba_info}: **{status}**.",
        ephemeral=True,
    )
    return

  uwaga_degrad = (
      "\n🚨 · **UWAGA:** Pracownik osiągnął **`3/3`** minusów — **wymagana"
      " degradacja**!"
      if poziom == 3
      else ""
  )
  opis = (
      "👤 **INFORMACJE O PRACOWNIKU**\n"
      f"{LINIA_SZEROKA}\n"
      f"🪪 · **Pracownik:** {osoba_info}\n"
      f"➖ · **Nadano Minusów:** `{dodano_faktycznie}`\n"
      f"🔻 · **Aktualny Próg Minusów:** `{etykieta}`\n"
      f"📝 · **Powód Nadania:** **{powod_czysty}**{uwaga_degrad}\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      f"{LINIA_SZEROKA}\n"
      f"👑 · **Przyznał:** {nadajacy_ping}"
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × MINUSY",
      description=opis,
      color=KOLOR_LSC_CZERWONY,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await wyslij_do_kanalu_pmp(
      interaction.guild,
      embed=embed,
      ghost_ping_content=zbuduj_pingi_pracownikow([osoba]),
      view=CofnijMinusView([osoba.id]),
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "minus",
      f"Osoba: {osoba_info} | Dodano: `+{dodano_faktycznie}` | Próg:"
      f" `{etykieta}` | Powód: `{powod_czysty}`",
  )
  await interaction.response.send_message(
      f"✅ Nadano `+{dodano_faktycznie}` minusów (`{etykieta}`) dla"
      f" {osoba_info}.",
      ephemeral=True,
  )


@bot.tree.command(
    name="minusy",
    description="[Kadra LSC] Nadaj progi minusów wielu osobom naraz",
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób, np. @osoba1 @osoba2 @osoba3",
    powod="Wspólny powód przyznania minusów",
    ilosc="Liczba progów minusów na osobę (domyślnie 1)",
)
async def minusy_cmd(
    interaction: discord.Interaction,
    osoby: str,
    powod: str,
    ilosc: app_commands.Range[int, 1, 3] = 1,
):
  if not czy_kadra_pmp(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień do nadawania minusów.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  members = wyodrebnij_wielu_czlonkow(osoby, interaction.guild)
  if not members:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych osób. Wklej pingi `@osoba` lub ID.",
        ephemeral=True,
    )
    return

  powod_czysty = czysta_wartosc_kodu(powod)
  nadajacy_ping = format_tylko_ping(interaction.user)
  przyznani: list[str] = []
  przyznani_members: list[discord.Member] = []
  pominieti: list[str] = []
  przyznane_id: list[int] = []
  ma_trzy_minusy = False

  for m in members:
    (
        ok,
        poziom,
        etykieta,
        dodano_faktycznie,
        status,
    ) = await nadaj_minusy_pracownikowi(
        interaction.guild, m, interaction.user, ilosc=ilosc
    )
    if ok:
      przyznani_members.append(m)
      przyznane_id.append(m.id)
      dopisek_3 = " — **DEGRAD (`3/3`)!**" if poziom == 3 else ""
      if poziom == 3:
        ma_trzy_minusy = True
      przyznani.append(
          f"🔻 · {format_ping_i_nick(m)} (+`{dodano_faktycznie}`) — próg:"
          f" `{etykieta}`{dopisek_3}"
      )
    else:
      pominieti.append(f"• {format_ping_i_nick(m)} ({status})")

  if not przyznani:
    await interaction.response.send_message(
        "⚠️ Nikomu nie przyznano minusów:\n" + "\n".join(pominieti),
        ephemeral=True,
    )
    return

  uwaga_degrad = (
      "\n🚨 · **UWAGA:** Wśród oznaczonych są osoby z **`3/3`** minusów —"
      " **należy nadać degradację**!"
      if ma_trzy_minusy
      else ""
  )
  opis = (
      "👥 **INFORMACJE O PRACOWNIKACH**\n"
      f"{LINIA_SZEROKA}\n"
      f"➖ · **Minusy / osoba:** `{ilosc}`\n"
      f"📝 · **Powód Nadania:** **{powod_czysty}**{uwaga_degrad}\n\n"
      + "\n".join(przyznani)
      + "\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      f"{LINIA_SZEROKA}\n"
      f"👑 · **Przyznał:** {nadajacy_ping}"
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × MINUSY GRUPOWE",
      description=opis,
      color=KOLOR_LSC_CZERWONY,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await wyslij_do_kanalu_pmp(
      interaction.guild,
      embed=embed,
      ghost_ping_content=zbuduj_pingi_pracownikow(przyznani_members),
      view=CofnijMinusView(przyznane_id),
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "minusy",
      f"Przyznano dla {len(przyznani)} os. (po +{ilosc}) | Powód:"
      f" `{powod_czysty}`",
  )

  info_dod = (
      "\n⚠️ Pominięto:\n" + "\n".join(pominieti) if pominieti else ""
  )
  await interaction.response.send_message(
      f"✅ Wysłano minusy dla **{len(przyznani)}** osób.{info_dod}",
      ephemeral=True,
  )


@bot.tree.command(
    name="pochwala",
    description=(
        "[Kadra LSC] Nadaj pochwały (1/2 lub 2/2; przy 2/2 przyznaje +1 plusa)"
    ),
)
@app_commands.describe(
    osoba="Pracownik, któremu nadajesz pochwały",
    powod="Powód przyznania pochwał",
    ilosc="Liczba progów pochwał do nadania (domyślnie 1)",
)
async def pochwala_cmd(
    interaction: discord.Interaction,
    osoba: discord.Member,
    powod: str,
    ilosc: app_commands.Range[int, 1, 2] = 1,
):
  if not czy_kadra_pmp(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień do nadawania pochwał.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  (
      ok,
      poziom,
      etykieta,
      dodano_faktycznie,
      plusy_dodane,
      stan_plusow,
      info_plusa,
  ) = await nadaj_pochwaly_pracownikowi(
      interaction.guild, osoba, interaction.user, ilosc=ilosc
  )
  powod_czysty = czysta_wartosc_kodu(powod)
  osoba_info = format_ping_i_nick(osoba)
  nadajacy_ping = format_tylko_ping(interaction.user)

  if not ok:
    await interaction.response.send_message(
        f"⚠️ Nie przyznano pochwał dla {osoba_info}: **{info_plusa}**.",
        ephemeral=True,
    )
    return

  info_2_na_2 = ""
  if poziom == 2:
    if plusy_dodane > 0:
      info_2_na_2 = (
          "\n⭐ · **POCHWAŁA 2/2:** Osiągnięto pełne `2/2` pochwał —"
          f" **przyznano +{plusy_dodane} plusa** (aktualnie"
          f" `{stan_plusow}/20`)!"
      )
    else:
      info_2_na_2 = (
          "\n⭐ · **POCHWAŁA 2/2:** Osiągnięto pełne `2/2` pochwał"
          f" (*plus nieprzyznany: {info_plusa}*)."
      )

  opis = (
      "👤 **INFORMACJE O PRACOWNIKU**\n"
      f"{LINIA_SZEROKA}\n"
      f"🪪 · **Pracownik:** {osoba_info}\n"
      f"🏅 · **Nadano Pochwał:** `{dodano_faktycznie}` (`{etykieta}`)\n"
      f"📝 · **Powód Nadania:** **{powod_czysty}**{info_2_na_2}\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      f"{LINIA_SZEROKA}\n"
      f"👑 · **Przyznał:** {nadajacy_ping}"
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × POCHWAŁY",
      description=opis,
      color=KOLOR_LSC_NIEBIESKI,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await wyslij_do_kanalu_pmp(
      interaction.guild,
      embed=embed,
      ghost_ping_content=zbuduj_pingi_pracownikow([osoba]),
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "pochwala",
      (
          f"Osoba: {osoba_info} | Dodano: `+{dodano_faktycznie}` | Pochwała:"
          f" `{etykieta}` | Plusy: `+{plusy_dodane}` | Powód:"
          f" `{powod_czysty}`"
      ),
  )
  await interaction.response.send_message(
      f"✅ Nadano `+{dodano_faktycznie}` pochwał (`{etykieta}`) dla"
      f" {osoba_info}.",
      ephemeral=True,
  )


@bot.tree.command(
    name="pochwaly",
    description=(
        "[Kadra LSC] Nadaj pochwały wielu osobom naraz (1/2 lub 2/2)"
    ),
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób, np. @osoba1 @osoba2 @osoba3",
    powod="Wspólny powód przyznania pochwał",
    ilosc="Liczba progów pochwał na osobę (domyślnie 1)",
)
async def pochwaly_cmd(
    interaction: discord.Interaction,
    osoby: str,
    powod: str,
    ilosc: app_commands.Range[int, 1, 2] = 1,
):
  if not czy_kadra_pmp(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień do nadawania pochwał.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  members = wyodrebnij_wielu_czlonkow(osoby, interaction.guild)
  if not members:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych osób. Wklej pingi `@osoba` lub ID.",
        ephemeral=True,
    )
    return

  powod_czysty = czysta_wartosc_kodu(powod)
  nadajacy_ping = format_tylko_ping(interaction.user)
  przyznani: list[str] = []
  przyznani_members: list[discord.Member] = []
  pominieti: list[str] = []
  byl_plus_z_pochwaly = False

  for m in members:
    (
        ok,
        poziom,
        etykieta,
        dodano_faktycznie,
        plusy_dodane,
        stan_plusow,
        info_plusa,
    ) = await nadaj_pochwaly_pracownikowi(
        interaction.guild, m, interaction.user, ilosc=ilosc
    )
    if ok:
      przyznani_members.append(m)
      dopisek_plus = ""
      if poziom == 2:
        if plusy_dodane > 0:
          byl_plus_z_pochwaly = True
          dopisek_plus = (
              f" — **+{plusy_dodane} PLUS (`{stan_plusow}/20`)!**"
          )
        else:
          dopisek_plus = f" (*plus: {info_plusa}*)"
      przyznani.append(
          f"🏅 · {format_ping_i_nick(m)} (+`{dodano_faktycznie}`) —"
          f" pochwała: `{etykieta}`{dopisek_plus}"
      )
    else:
      pominieti.append(f"• {format_ping_i_nick(m)} ({info_plusa})")

  if not przyznani:
    await interaction.response.send_message(
        "⚠️ Nikomu nie przyznano pochwał:\n" + "\n".join(pominieti),
        ephemeral=True,
    )
    return

  info_dod_embed = (
      "\n⭐ · **INFO:** Pochwały na poziomie `2/2` automatycznie przyznały"
      " **+1 plusa**!"
      if byl_plus_z_pochwaly
      else ""
  )
  opis = (
      "👥 **INFORMACJE O PRACOWNIKACH**\n"
      f"{LINIA_SZEROKA}\n"
      f"🏅 · **Pochwały / osoba:** `{ilosc}`\n"
      f"📝 · **Powód Nadania:** **{powod_czysty}**{info_dod_embed}\n\n"
      + "\n".join(przyznani)
      + "\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      f"{LINIA_SZEROKA}\n"
      f"👑 · **Przyznał:** {nadajacy_ping}"
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × POCHWAŁY GRUPOWE",
      description=opis,
      color=KOLOR_LSC_NIEBIESKI,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await wyslij_do_kanalu_pmp(
      interaction.guild,
      embed=embed,
      ghost_ping_content=zbuduj_pingi_pracownikow(przyznani_members),
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "pochwaly",
      f"Przyznano dla {len(przyznani)} os. (po +{ilosc}) | Powód:"
      f" `{powod_czysty}`",
  )

  info_dod = (
      "\n⚠️ Pominięto:\n" + "\n".join(pominieti) if pominieti else ""
  )
  await interaction.response.send_message(
      f"✅ Wysłano pochwały dla **{len(przyznani)}** osób.{info_dod}",
      ephemeral=True,
  )


# --- KOMENDY ODZNAK (TYLKO ZARZĄD LSC) ---
@bot.tree.command(
    name="nadajodznake",
    description="[Zarząd] Dodaj osobę od razu do odznaki, np. '180 James Carter'",
)
@app_commands.describe(
    wpis="Numer oraz imię i nazwisko, np. 180 James Carter",
)
async def nadajodznake_cmd(interaction: discord.Interaction, wpis: str):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może zarządzać odznakami.", ephemeral=True
    )
    return
  if not interaction.guild:
    return

  numer_czysty, osoba_czysty = parsuj_numer_i_osobe(wpis)
  if not numer_czysty or not osoba_czysty:
    await interaction.response.send_message(
        "❌ Zły format. Wpisz numer i osobę, np. `180 James Carter`.",
        ephemeral=True,
    )
    return

  _, komunikat, _ = await dodaj_odznake_do_listy(
      guild=interaction.guild,
      zarzadzajacy=interaction.user,
      numer_czysty=numer_czysty,
      osoba_czysty=osoba_czysty,
      zrodlo_komendy="nadajodznake",
      wyslij_potwierdzenie_w_grze=False,
  )
  await interaction.response.send_message(
      komunikat,
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="zmiendane",
    description=(
        "[Zarząd] Zmień dane osobowe przypisane do istniejącego numeru odznaki"
    ),
)
@app_commands.describe(
    numer="Numer odznaki na liście, np. 180",
    nowe_dane="Nowe dane osobowe obok odznaki, np. Jan Kowalski",
)
async def zmiendane_cmd(
    interaction: discord.Interaction,
    numer: str,
    nowe_dane: str,
):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może zarządzać odznakami.", ephemeral=True
    )
    return
  if not interaction.guild:
    return

  numer_czysty = re.sub(r"[^0-9A-Za-z]+", "", numer).strip()
  nowe_dane_czyste = czysta_wartosc_kodu(nowe_dane)
  if not numer_czysty or not nowe_dane_czyste or nowe_dane_czyste == "Brak":
    await interaction.response.send_message(
        "❌ Podaj poprawny **numer odznaki** oraz **nowe dane osobowe**.",
        ephemeral=True,
    )
    return

  await interaction.response.defer(ephemeral=True)

  stan = await wczytaj_stan_odznak_async()
  sec_key, idx, item = _znajdz_wpis_po_numerze(stan["wpisy"], numer_czysty)
  if sec_key is None or idx is None or item is None:
    await interaction.followup.send(
        f"❌ Nie znaleziono odznaki `[{numer_czysty}]` na liście.",
        ephemeral=True,
    )
    return

  stare_dane = str(item.get("osoba", "")).strip()
  dopasowany_member = znajdz_osobe_na_dc(interaction.guild, nowe_dane_czyste)
  nowy_user_id = (
      dopasowany_member.id if dopasowany_member else item.get("user_id")
  )

  stan["wpisy"][sec_key][idx] = {
      "numer": numer_czysty,
      "osoba": nowe_dane_czyste,
      "user_id": nowy_user_id,
  }

  await zapisz_stan_odznak_async(stan)
  await synchronizuj_embed_odznak(interaction.guild, stan)

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "zmiendane",
      f"Odznaka `[{numer_czysty}]`: `{stare_dane}` → `{nowe_dane_czyste}`",
  )

  await interaction.followup.send(
      f"✅ Zaktualizowano dane dla odznaki **`[{numer_czysty}]`**:\n"
      f"• Poprzednio: `{stare_dane}`\n"
      f"• Nowe dane: **`{nowe_dane_czyste}`**",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="odznakausun",
    description="[Zarząd] Usuń osobę z odznaki, np. wpisz '17 Martini Gusini'",
)
@app_commands.describe(
    wpis="Numer oraz opcjonalnie imię i nazwisko, np. 17 Martini Gusini",
)
async def odznakausun_cmd(interaction: discord.Interaction, wpis: str):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może zarządzać odznakami.", ephemeral=True
    )
    return
  if not interaction.guild:
    return

  numer_czysty, _ = parsuj_usuniecie_odznaki(wpis)
  if not numer_czysty:
    await interaction.response.send_message(
        "❌ Zły format. Wpisz np. `17 Martini Gusini`.",
        ephemeral=True,
    )
    return

  stan = await wczytaj_stan_odznak_async()
  sec_key, idx, item = _znajdz_wpis_po_numerze(stan["wpisy"], numer_czysty)
  if sec_key is None or idx is None or item is None:
    await interaction.response.send_message(
        f"❌ Nie znaleziono odznaki `{numer_czysty}` na liście.",
        ephemeral=True,
    )
    return

  usuniety = dict(stan["wpisy"][sec_key].pop(idx))
  await zapisz_stan_odznak_async(stan)
  await synchronizuj_embed_odznak(interaction.guild, stan)

  log_linia = f"- {usuniety['numer']} {usuniety['osoba']}"
  wyslano = await wyslij_oczekujaca_zmiane_odznaki(
      interaction.guild,
      stan,
      tytul_akcji="USUNIĘCIE ODZNAKI",
      blok_zmian=log_linia,
      wywolujacy=interaction.user,
      akcja_payload={
          "typ": "usun_odznake",
          "log_linia": log_linia,
          "cofniecia": [{
              "akcja": "przywroc_wpis",
              "sek_key": sec_key,
              "wpis": usuniety,
          }],
      },
      kolor=KOLOR_LSC_CZERWONY,
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "odznakausun",
      f"`{log_linia}` | Potwierdzenie wysłane: `{wyslano}`",
  )

  info_potw = (
      "Wysłano kartę potwierdzenia na kanał zmian w grze."
      if wyslano
      else "⚠️ Nie udało się wysłać karty potwierdzenia."
  )
  await interaction.response.send_message(
      f"✅ Usunięto `{log_linia}` z listy odznak. {info_potw}",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="odznakazmien",
    description=(
        "[Zarząd] Przenieś odznakę na inny numer, np. '15 na 20' lub '15 ->"
        " 20'"
    ),
)
@app_commands.describe(
    zmiana="Stary i nowy numer, np. 15 na 20 lub 15 -> 20",
)
async def odznakazmien_cmd(interaction: discord.Interaction, zmiana: str):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może zarządzać odznakami.", ephemeral=True
    )
    return
  if not interaction.guild:
    return

  match = re.search(
      r"^\s*\[?(\d+)\]?\s*(?:na|->|→|=>|➔|➡|—>|–>)\s*\[?(\d+)\]?\s*$",
      zmiana.strip(),
      flags=re.IGNORECASE,
  )
  if not match:
    await interaction.response.send_message(
        "❌ Zły format. Wpisz np. `15 na 20` lub `15 -> 20`.",
        ephemeral=True,
    )
    return

  stary_nr = match.group(1).strip()
  nowy_nr = match.group(2).strip()

  stan = await wczytaj_stan_odznak_async()
  sec_key, idx, item = _znajdz_wpis_po_numerze(stan["wpisy"], stary_nr)
  if sec_key is None or idx is None or item is None:
    await interaction.response.send_message(
        f"❌ Nie znaleziono odznaki `{stary_nr}` na liście.",
        ephemeral=True,
    )
    return

  if nowy_nr != stary_nr:
    zajete_sec, _, _ = _znajdz_wpis_po_numerze(stan["wpisy"], nowy_nr)
    if zajete_sec:
      await interaction.response.send_message(
          f"⚠️ Numer odznaki `{nowy_nr}` jest już zajęty na liście.",
          ephemeral=True,
      )
      return

  osoba_wpisu = str(item.get("osoba", "")).strip()
  uid_wpisu = item.get("user_id")
  stary_wpis_kopia = dict(item)

  tekst_rangi, role_id_rangi, _ = odczytaj_range_manualnie(
      nowy_nr, interaction.guild
  )
  dopasowany_key, _ = dopasuj_sekcje_po_widelkach(stan, nowy_nr)
  docelowy_key = dopasowany_key or _znajdz_lub_utworz_range(
      stan,
      role_id=role_id_rangi or 0,
      nazwa="" if role_id_rangi else tekst_rangi,
  )

  stan["wpisy"][sec_key].pop(idx)
  stan["wpisy"].setdefault(docelowy_key, []).append({
      "numer": nowy_nr,
      "osoba": osoba_wpisu,
      "user_id": uid_wpisu,
  })
  await zapisz_stan_odznak_async(stan)
  await synchronizuj_embed_odznak(interaction.guild, stan)

  blok_zmiany = f"[{stary_nr}] → [{nowy_nr}] {osoba_wpisu}"
  wyslano = await wyslij_oczekujaca_zmiane_odznaki(
      interaction.guild,
      stan,
      tytul_akcji="ZMIANA NUMERU ODZNAKI",
      blok_zmian=blok_zmiany,
      wywolujacy=interaction.user,
      akcja_payload={
          "typ": "zmien_odznake",
          "log_linia": blok_zmiany,
          "cofniecia": [{
              "akcja": "cofnij_przeniesienie",
              "nowy_numer": nowy_nr,
              "stary_sek_key": sec_key,
              "stary_wpis": stary_wpis_kopia,
          }],
      },
      kolor=KOLOR_LSC_ZLOTO,
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "odznakazmien",
      f"`{stary_nr} -> {nowy_nr}` ({osoba_wpisu}) | Ranga: `{tekst_rangi}`"
      f" | Potwierdzenie wysłane: `{wyslano}`",
  )

  info_potw = (
      "Wysłano kartę potwierdzenia na kanał zmian w grze."
      if wyslano
      else "⚠️ Nie udało się wysłać karty potwierdzenia."
  )
  await interaction.response.send_message(
      f"✅ Zmieniono odznakę `{stary_nr} -> {nowy_nr}` ({osoba_wpisu},"
      f" {tekst_rangi}). {info_potw}",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="odznaki",
    description=(
        "[Zarząd] Wklej listę odznak z pingami ról i odznakami — bot"
        " utworzy/zaktualizuje embed"
    ),
)
@app_commands.describe(
    lista="Wklej pełną listę odznak (np. > @Rola a pod nią [1] - Imię Nazwisko)",
)
async def odznaki_cmd(interaction: discord.Interaction, lista: str):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może zarządzać odznakami.", ephemeral=True
    )
    return
  if not interaction.guild:
    return

  await interaction.response.defer(ephemeral=True)

  sekcje_w_kolejnosci, wpisy_w_kolejnosci = parsuj_liste_odznak_z_rangami(
      lista
  )
  if not sekcje_w_kolejnosci and not wpisy_w_kolejnosci:
    await interaction.followup.send(
        "❌ Nie rozpoznano żadnych rang ani wpisów odznak. Upewnij się, że"
        " wkleiłeś listę w formacie `> @Rola` oraz `[1] - Imię Nazwisko`.",
        ephemeral=True,
    )
    return

  stan = await wczytaj_stan_odznak_async()
  nowa_kolejnosc: list[dict] = [dict(r) for r in RECZNIE_RANGI_ODZNAK]
  nowe_wpisy: dict[str, list[dict]] = {
      r["key"]: [] for r in RECZNIE_RANGI_ODZNAK
  }

  for sek in sekcje_w_kolejnosci:
    _znajdz_lub_utworz_range(
        {"kolejnosc": nowa_kolejnosc, "wpisy": nowe_wpisy},
        role_id=int(sek["role_id"]),
        nazwa=str(sek.get("nazwa", "")),
    )

  for wpis in wpisy_w_kolejnosci:
    nr = wpis["numer"]
    osoba = wpis["osoba"]
    dopasowany_key, _ = dopasuj_sekcje_po_widelkach(
        {"kolejnosc": nowa_kolejnosc, "wpisy": nowe_wpisy}, nr
    )
    if dopasowany_key:
      doc_key = dopasowany_key
    else:
      t_ranga, r_id_ranga, _ = odczytaj_range_manualnie(nr, interaction.guild)
      doc_key = _znajdz_lub_utworz_range(
          {"kolejnosc": nowa_kolejnosc, "wpisy": nowe_wpisy},
          role_id=r_id_ranga or 0,
          nazwa="" if r_id_ranga else t_ranga,
      )

    dopasowany_dc = znajdz_osobe_na_dc(interaction.guild, osoba)
    nowe_wpisy.setdefault(doc_key, []).append({
        "numer": nr,
        "osoba": osoba,
        "user_id": dopasowany_dc.id if dopasowany_dc else None,
    })

  stan["kolejnosc"] = nowa_kolejnosc
  stan["wpisy"] = nowe_wpisy
  stan["channel_id"] = KANAL_ODZNAKI_ID
  await zapisz_stan_odznak_async(stan)

  msg = await synchronizuj_embed_odznak(interaction.guild, stan)
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "odznaki",
      f"Zaktualizowano listę odznak: `{len(wpisy_w_kolejnosci)}` wpisów",
  )

  if msg:
    await interaction.followup.send(
        f"✅ Zaktualizowano listę odznak (`{len(wpisy_w_kolejnosci)}` wpisów)"
        f" na kanale <#{KANAL_ODZNAKI_ID}>.",
        ephemeral=True,
    )
  else:
    await interaction.followup.send(
        f"❌ Nie znaleziono kanału tekstowego o ID `{KANAL_ODZNAKI_ID}`.",
        ephemeral=True,
    )


@bot.tree.command(
    name="odznakizrob",
    description=(
        "[Zarząd] Masowe usuwanie (- nr), przenoszenie (nr -> nr) i"
        " dodawanie (+ nr osoba) odznak"
    ),
)
@app_commands.describe(
    zmiany=(
        "Wklej linie: '- 1 2 3' (usuń), '1 -> 5' (przenieś) lub '+ 10 Jan"
        " Kowalski' (dodaj)"
    ),
)
async def odznakizrob_cmd(interaction: discord.Interaction, zmiany: str):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może zarządzać odznakami.", ephemeral=True
    )
    return
  if not interaction.guild:
    return

  usuniecia, zmiany_lista, dodania_lista = parsuj_grupowe_awanse_i_usuniecia(
      zmiany
  )
  if not usuniecia and not zmiany_lista and not dodania_lista:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych zmian. Użyj formatów: `- 1 2`, `1 -> 5` lub"
        " `+ 10 Jan Kowalski`.",
        ephemeral=True,
    )
    return

  await interaction.response.defer(ephemeral=True)

  stan = await wczytaj_stan_odznak_async()
  podsumowanie_zmian, cofniecia = _zastosuj_grupowe_zmiany_w_stanie(
      guild=interaction.guild,
      stan=stan,
      usuniecia_lista=usuniecia,
      zmiany_lista=[[a, b] for a, b in zmiany_lista],
      dodania_lista=[[a, b] for a, b in dodania_lista],
  )
  await zapisz_stan_odznak_async(stan)
  await synchronizuj_embed_odznak(interaction.guild, stan)

  blok_podgladu = _format_podgladu_grupowych_zmian(
      usuniecia, zmiany_lista, dodania_lista
  )
  wyslano = await wyslij_oczekujaca_zmiane_odznaki(
      interaction.guild,
      stan,
      tytul_akcji="ZMIANY ODZNAK (/odznakizrob)",
      blok_zmian=blok_podgladu,
      wywolujacy=interaction.user,
      akcja_payload={
          "typ": "grupowe_zmiany",
          "log_linia": podsumowanie_zmian,
          "cofniecia": cofniecia,
      },
      kolor=KOLOR_LSC_ZLOTO,
  )

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "odznakizrob",
      f"{podsumowanie_zmian} | Potwierdzenie wysłane: `{wyslano}`",
  )

  info_potw = (
      "Wysłano kartę potwierdzenia na kanał zmian w grze."
      if wyslano
      else "⚠️ Nie udało się wysłać karty potwierdzenia."
  )
  await interaction.followup.send(
      f"✅ Wykonano zmiany: **{podsumowanie_zmian}**. {info_potw}",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


# --- KOMENDY TICKETÓW ---
@bot.tree.command(
    name="panel_ticketow",
    description="[Zarząd] Wyślij panel otwierania ticketów na bieżący kanał",
)
async def panel_ticketow_cmd(interaction: discord.Interaction):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może wysłać panel ticketów.", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, discord.TextChannel):
    await interaction.response.send_message(
        "❌ Tę komendę można użyć tylko na zwykłym kanale tekstowym.",
        ephemeral=True,
    )
    return

  await interaction.response.defer(ephemeral=True)
  embed = zbuduj_embed_panelu_ticketow(interaction.guild)
  view = PanelTworzeniaTicketowView()

  if LOGO_LSC_PATH.exists():
    plik = discord.File(LOGO_LSC_PATH, filename="logolsc.png")
    await interaction.channel.send(file=plik, embed=embed, view=view)
  else:
    await interaction.channel.send(embed=embed, view=view)

  if isinstance(interaction.user, discord.Member):
    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "panel_ticketow",
        f"Wysłano panel ticketów na <#{interaction.channel.id}>",
    )
  await interaction.followup.send(
      "✅ Wysłano panel ticketów.", ephemeral=True
  )


@bot.tree.command(
    name="close",
    description="[Zarząd] Zamknij aktualny ticket (podwójne potwierdzenie)",
)
async def close_cmd(interaction: discord.Interaction):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może zamknąć ticket.", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, (discord.TextChannel, discord.Thread)):
    await interaction.response.send_message(
        "❌ Ta komenda działa tylko na kanale lub wątku ticketu.",
        ephemeral=True,
    )
    return

  await interaction.response.send_message(
      "⚠️ **Pierwsze potwierdzenie (1/2):** Czy chcesz zamknąć ten ticket?",
      view=PierwszePotwierdzenieZamknieciaView(),
      ephemeral=True,
  )


def czy_od_mechanika(member: discord.Member) -> bool:
  klucze = [s["key"] for s in STOPIE_HIERARCHIA]
  dozwolone = STOPIE_HIERARCHIA[: klucze.index("mechanik") + 1]
  role_ids = {r.id for r in member.roles}
  return any(s["role_id"] in role_ids for s in dozwolone)


@bot.command(name="tazer")
async def tazer_prefix_cmd(ctx: commands.Context):
  if not ctx.guild or not isinstance(ctx.author, discord.Member):
    return

  pracownik = ctx.author
  autor_kanalu = await znajdz_autora_ticketu(ctx.channel, None)
  if autor_kanalu and not czy_zarzad(autor_kanalu):
    pracownik = autor_kanalu

  bez_pingow = discord.AllowedMentions.none()
  rola_tazer = ctx.guild.get_role(ROLA_TAZER_ID)
  if not rola_tazer:
    await ctx.send("❌ Nie znaleziono roli **TAZER** na serwerze.")
    return

  # 1. Najpierw: czy pracownik ma już TAZER?
  if rola_tazer in pracownik.roles:
    await ctx.send(
        f"ℹ️ {pracownik.mention} ma już rangę **TAZER**. Nie zabrano plusów.",
        allowed_mentions=bez_pingow,
    )
    return

  if not czy_od_mechanika(pracownik):
    await ctx.send("❌ **TAZER** jest dostępny dopiero od rangi **Mechanik**.")
    return

  # 2. Czy ma co najmniej 2 plusy?
  obecne = sprawdz_obecny_poziom_plusa(pracownik)
  if obecne < 2:
    await ctx.send(
        f"❌ {pracownik.mention} Masz za mało plusów (`{obecne}/20`)."
        " Wymagane są minimum **2 plusy**."
    )
    return

  # 3. Najpierw rola, żeby plusy nie przepadły, gdy nie da się jej nadać
  try:
    await pracownik.add_roles(rola_tazer, reason="Wymiana 2 plusów (!tazer)")
  except discord.HTTPException:
    await ctx.send("❌ Nie udało się nadać roli **TAZER**. Nie zabrano plusów.")
    return

  # 4. Dopiero teraz zabieramy 2 plusy
  ok, poprzedni, nowy, zabrano, status = await zabierz_plusy_pracownikowi(
      ctx.guild, pracownik, powod="Wymiana na TAZER (!tazer)", ilosc=2
  )
  if not ok:
    await pracownik.remove_roles(rola_tazer, reason="Nieudana wymiana plusów")
    await ctx.send(f"❌ Nie udało się zabrać plusów: {status}")
    return

  osoba_info = format_ping_i_nick(pracownik)
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × WYMIANA NA TAZER",
      description=(
          "👤 **INFORMACJE O PRACOWNIKU**\n"
          f"{LINIA_SZEROKA}\n"
          f"🪪 · **Pracownik:** {osoba_info}\n"
          f"➖ · **Zabrano Plusów:** `{zabrano}`\n"
          f"⭐ · **Stan Plusów:** `{poprzedni}/20` → **`{nowy}/20`**\n"
          f"⚡ · **Nadana Rola:** {rola_tazer.mention}\n\n"
          "📋 **DODATKOWE INFORMACJE**\n"
          f"{LINIA_SZEROKA}\n"
          f"⌨️ · **Zgłosił:** {format_tylko_ping(ctx.author)}"
      ),
      color=KOLOR_LSC_ZLOTO,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")
  await wyslij_do_kanalu_pmp(
      ctx.guild,
      embed=embed,
      ghost_ping_content=zbuduj_pingi_pracownikow([pracownik]),
  )
  await ctx.send(
      f"# Zabrano 2 plusy za rangę TAZER\n🔔 <@&{ROL_PING_ZARZAD_ID}>",
      allowed_mentions=discord.AllowedMentions(
          roles=True, users=False, everyone=False
      ),
  )
  await wyslij_log_komendy(
      ctx.guild,
      ctx.author,
      "!tazer",
      f"Pracownik: {osoba_info} | Zabrano: `-{zabrano}`"
      f" (`{poprzedni}/20` -> `{nowy}/20`)",
  )


# ==============================================================================
# GENERATOR PLAKIETEK LSC
# Wklej ten blok w głównym pliku bota PRZED sekcją "10. START APLIKACJI".
# ==============================================================================
_PLAKIETKA_RANGI = "/opis ~w~ LSC ~n~ {tytul} ~n~~w~[~HC_118~{{nr}}~w~] {{imie}}"

# Kolejność ma znaczenie: bot bierze pierwszy pasujący szablon.
SZABLONY_PLAKIETEK: list[dict] = [
    {"nazwa": "Szef", "role_ids": [1100715969439084575],
     "szablon": "/opis ~r~ LSC ~n~ ~w~~h~Szefowa ~h~~n~~w~[~r~{nr}~w~] ~italic~{imie}"},
    {"nazwa": "Zastępca Szefa", "role_ids": [1100716192701878333],
     "szablon": "/opis ~w~ LSC ~n~ ~r~~h~Zastępca Szefowej ~h~~n~~w~[~r~{nr}~w~] ~italic~{imie}"},
    {"nazwa": "Asystent Szefa", "role_ids": [1100716295806275668],
     "szablon": "/opis ~w~ LSC ~n~ ~HC_142~~h~Asystent Szefowej ~h~~n~~w~[~r~{nr}~w~] ~h~{imie}~h~"},
    {"nazwa": "Kierownik", "role_ids": [1100716566250791035],
     "szablon": "/opis ~w~ LSC ~n~ ~c~~h~Kierownik ~h~~n~~w~[~r~{nr}~w~] ~h~{imie}~h~"},
    {"nazwa": "Inżynier", "role_ids": [1300900654323339295], "domyslny_nr": "00",
     "szablon": "/opis ~HC_151~LSC~n~ ~HC_142~ Inżynier ~n~~w~[~HC_41~{nr}~w~]~w~{imie}"},
    {"nazwa": "Trial Inżynier", "role_ids": [1386424398759723019], "domyslny_nr": "00",
     "szablon": "/opis ~HC_39~LSC~n~ ~HC_112~ Trial Inżynier ~n~~w~[~HC_130~{nr}~w~]~w~{imie}"},
    {"nazwa": "Ochrona LSC", "role_names": ["ochrona"],
     "szablon": _PLAKIETKA_RANGI.format(tytul="~HC_159~ Ochrona LSC")},
    {"nazwa": "Majster", "role_ids": [1100855738324242523],
     "szablon": _PLAKIETKA_RANGI.format(tytul="~HC_159~Majster")},
    {"nazwa": "Fachowiec", "role_ids": [1100855741126017226],
     "szablon": _PLAKIETKA_RANGI.format(tytul="~HC_118~Fachowiec")},
    {"nazwa": "Starszy Mechanik", "role_ids": [1100855739586719904],
     "szablon": _PLAKIETKA_RANGI.format(tytul="~HC_166~Starszy Mechanik")},
    {"nazwa": "Mechanik", "role_ids": [1212508173269737512],
     "szablon": _PLAKIETKA_RANGI.format(tytul="~y~Mechanik")},
    {"nazwa": "Młodszy Mechanik", "role_ids": [1100855942725251112],
     "szablon": _PLAKIETKA_RANGI.format(tytul="~HC_148~Młodszy Mechanik")},
    {"nazwa": "Praktykant", "role_ids": [1100855989256863764],
     "szablon": _PLAKIETKA_RANGI.format(tytul="~HC_155~Praktykant")},
    {"nazwa": "Pracownik Tygodnia", "role_names": ["pracownik tygodnia", "potw"],
     "szablon": "/opis ~h~~HC_96~LSC~n~~HC_0~★ ~HC_211~Pracownik Tygalalala ~HC_0~★~n~~HC_96~{imie}"},
    {"nazwa": "Event", "role_names": ["event"],
     "szablon": "/opis ~y~ ~h~ Los Santos Customs ~n~ ~r~ ~h~ EVENT ~w~ ~n~ [{nr}]"},
    {"nazwa": "Wolontariusz", "role_names": ["wolontariusz"],
     "szablon": "/opis 🔧~HC_126~ LSC🔧 ~n~ ~HC_48~Wolontariusz ~n~~w~{imie}"},
]


def wykryj_szablon_plakietki(member: discord.Member) -> dict | None:
  role_ids = {r.id for r in member.roles}
  for s in SZABLONY_PLAKIETEK:
    if role_ids.intersection(s.get("role_ids", [])):
      return s
  nazwy_rol = [_normalizuj_nazwe(r.name) for r in member.roles]
  for s in SZABLONY_PLAKIETEK:
    if any(n in nazwa for n in s.get("role_names", []) for nazwa in nazwy_rol):
      return s
  return None


def generuj_tekst_plakietki(member: discord.Member, stan: dict) -> str:
  numer, imie = None, None
  for lista in stan.get("wpisy", {}).values():
    for item in lista:
      if item.get("user_id") == member.id:
        numer = str(item.get("numer", "")).strip() or None
        imie = str(item.get("osoba", "")).strip() or None
        break
    if numer:
      break

  if not numer:
    match = re.match(r"^\[(\d+)\]", member.display_name.strip())
    numer = match.group(1) if match else None
  if not imie:
    imie = re.sub(r"^\[[^\]]+\]\s*", "", member.display_name).strip() or member.name
  imie = re.sub(r"\s+", " ", imie)

  s = wykryj_szablon_plakietki(member)
  if not s:
    s = {"szablon": _PLAKIETKA_RANGI.format(tytul="~HC_118~Mechanik")}
  nr = numer or s.get("domyslny_nr", "XX")
  return s["szablon"].replace("{nr}", nr).replace("{imie}", imie)


class ZapiszCustomPlakietkeModal(
    discord.ui.Modal, title="Zapisz swoją plakietkę — LSC"
):
  plakietka_input = discord.ui.TextInput(
      label="Wklej swoją plakietkę (/opis ...)",
      placeholder="/opis ~r~ LSC ~n~ ...",
      style=discord.TextStyle.paragraph,
      required=True,
      max_length=400,
  )

  async def on_submit(self, interaction: discord.Interaction):
    tresc = self.plakietka_input.value.strip().replace("```", "")
    if not tresc:
      await interaction.response.send_message("❌ Pusta plakietka.", ephemeral=True)
      return
    # Zapis do Supabase może trwać dłużej niż 3 s, które daje Discord
    await interaction.response.defer(ephemeral=True)
    try:
      stan = await wczytaj_stan_odznak_async()
      stan.setdefault("custom_plakietki", {})[str(interaction.user.id)] = tresc
      await zapisz_stan_odznak_async(stan)
    except BladBazy:
      await interaction.followup.send(
          "❌ Baza jest chwilowo niedostępna. Nie zapisano, spróbuj później.",
          ephemeral=True,
      )
      return
    await interaction.followup.send(
        f"✅ Zapisano Twoją plakietkę:\n```text\n{tresc}\n```", ephemeral=True
    )


class PanelPlakietekView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Generuj Plakietkę",
      style=discord.ButtonStyle.primary,
      custom_id="lsc_plakietka_generuj_btn",
      emoji="🪪",
  )
  async def generuj_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not isinstance(interaction.user, discord.Member):
      return
    await interaction.response.defer(ephemeral=True)
    try:
      stan = await wczytaj_stan_odznak_async()
    except BladBazy:
      stan = {}  # numer i imię zostaną wzięte z nicku
    s = wykryj_szablon_plakietki(interaction.user)
    ranga = s["nazwa"] if s else "Mechanik (domyślna)"
    tekst = generuj_tekst_plakietki(interaction.user, stan)
    await interaction.followup.send(
        f"🪪 Wykryta ranga: **{ranga}**\n"
        "Skopiuj i wklej w grze (`T` → `CTRL + V` → `ENTER`):\n"
        f"```text\n{tekst}\n```",
        ephemeral=True,
    )

  @discord.ui.button(
      label="Zapisz swoją plakietkę",
      style=discord.ButtonStyle.secondary,
      custom_id="lsc_plakietka_zapisz_btn",
      emoji="💾",
  )
  async def zapisz_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(ZapiszCustomPlakietkeModal())

  @discord.ui.button(
      label="Wyślij plakietkę custom",
      style=discord.ButtonStyle.success,
      custom_id="lsc_plakietka_wyslij_custom_btn",
      emoji="✨",
  )
  async def custom_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.defer(ephemeral=True)
    try:
      stan = await wczytaj_stan_odznak_async()
    except BladBazy:
      await interaction.followup.send(
          "❌ Baza jest chwilowo niedostępna, spróbuj później.", ephemeral=True
      )
      return
    zapisana = stan.get("custom_plakietki", {}).get(str(interaction.user.id))
    tekst = (
        f"✨ Twoja plakietka custom:\n```text\n{zapisana}\n```"
        if zapisana
        else "❌ Nie masz zapisanej plakietki. Kliknij **Zapisz swoją plakietkę**."
    )
    await interaction.followup.send(tekst, ephemeral=True)


def zbuduj_embed_panelu_plakietek() -> discord.Embed:
  embed = discord.Embed(
      title="🪪  GENERATOR PLAKIETEK",
      description=(
          "**Twoja wizytówka na służbie.** Jedno kliknięcie i masz gotową"
          " plakietkę z rangą i numerem odznaki.\n"
          f"{LINIA_SZEROKA}"
      ),
      color=KOLOR_LSC_ZLOTO,
  )
  embed.add_field(
      name="🎮  ZAKŁADANIE W GRZE",
      value=(
          "`1` Kliknij **Generuj Plakietkę**\n"
          "`2` Skopiuj tekst `CTRL + C`\n"
          "`3` Otwórz czat `T`\n"
          "`4` Wklej `CTRL + V` i wciśnij `ENTER`"
      ),
      inline=False,
  )
  embed.add_field(name="🪪  GENERUJ", value=">>> Według Twojej rangi", inline=True)
  embed.add_field(name="💾  ZAPISZ", value=">>> Własny wzór", inline=True)
  embed.add_field(name="✨  CUSTOM", value=">>> Pokaż zapisany", inline=True)
  embed.add_field(
      name="⚠️  PAMIĘTAJ",
      value=(
          "Plakietka jest **obowiązkowa** w trakcie pracy. Jej brak może"
          " skutkować **minusem**."
      ),
      inline=False,
  )
  stopka = "© 2026 Los Santos Customs  •  OsloRP × Plakietki"
  if LOGO_LSC_PATH.exists():
    logo = "attachment://logolsc.png"
    embed.set_author(name="LOS SANTOS CUSTOMS  •  OsloRP", icon_url=logo)
    embed.set_thumbnail(url=logo)
    embed.set_footer(text=stopka, icon_url=logo)
  else:
    embed.set_author(name="LOS SANTOS CUSTOMS  •  OsloRP")
    embed.set_footer(text=stopka)
  return embed


@bot.tree.command(
    name="panel_plakietek",
    description="[Zarząd] Wyślij panel generatora plakietek LSC",
)
@app_commands.describe(kanal="Kanał docelowy (domyślnie obecny)")
async def panel_plakietek_cmd(
    interaction: discord.Interaction, kanal: discord.TextChannel | None = None
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może wysłać panel plakietek.", ephemeral=True
    )
    return
  docelowy = kanal or interaction.channel
  if not isinstance(docelowy, discord.TextChannel):
    await interaction.response.send_message(
        "❌ Wybierz kanał tekstowy.", ephemeral=True
    )
    return

  await interaction.response.defer(ephemeral=True)
  embed = zbuduj_embed_panelu_plakietek()
  kwargs: dict = {"embed": embed, "view": PanelPlakietekView()}
  if LOGO_LSC_PATH.exists():
    kwargs["file"] = discord.File(LOGO_LSC_PATH, filename="logolsc.png")
  await docelowy.send(**kwargs)
  await interaction.followup.send(
      f"✅ Wysłano panel plakietek na {docelowy.mention}.", ephemeral=True
  )


# ==============================================================================
# 9. START BOTA
# ==============================================================================
# ==============================================================================
# DOSTAWY LSC (/dostawa)
# ==============================================================================
# nazwa: (kolor, emoji, czy coś od nich odbieramy)
FIRMY_DOSTAW = {
    "Burger Shot": {
        "kolor": "#E67E22", "emoji": "🍔",
        "dostarczono": [],
        "odebrano": ["100× Burger Vege", "100× Burger Double", "100× Kawa"],
    },
    "UwU Cafe": {
        "kolor": "#FF77B7", "emoji": "🐱",
        "dostarczono": [],
        "odebrano": ["100× Kawa Cappucino", "50× CATPU", "50× MOCHIBOX"],
    },
    "Weed Shop": {
        "kolor": "#2ECC71", "emoji": "🌿",
        "dostarczono": ["50× Baton LSC"],
        "odebrano": [
            "100× Żelki WEED", "50× Ciastko WEED", "50× Ciastka PUFF PUFF",
            "200× Herbata Ziołowa",
        ],
    },
    "LSPD": {
        "kolor": "#3498DB", "emoji": "🚓",
        "dostarczono": ["150× Baton LSC"],
        "odebrano": ["200× Wkład do tazera", "20× Tazer"],
    },
    "EMS": {
        "kolor": "#E74C3C", "emoji": "🚑",
        "dostarczono": ["70× Naprawka"],
        "odebrano": [],
    },
}


def moze_dodac_dostawe(user: discord.abc.User) -> bool:
  if not isinstance(user, discord.Member):
    return False
  dozwolone = {
      1143211475637387407,  # Zarząd LSC
      1300900654323339295,  # Inżynier
      1386424398759723019,  # Trial Inżynier
  }
  return any(r.id in dozwolone for r in user.roles)


def zbuduj_embed_dostawy(firma: str, user: discord.abc.User) -> discord.Embed:
  dane = FIRMY_DOSTAW[firma]
  embed = discord.Embed(
      title=f"{dane['emoji']}  DOSTAWA  •  {firma.upper()}",
      color=discord.Color.from_str(dane["kolor"]),
  )
  for naglowek, klucz in (
      ("📦  Dostarczyliśmy", "dostarczono"),
      ("📥  Odebraliśmy", "odebrano"),
  ):
    if dane[klucz]:
      embed.add_field(
          name=naglowek,
          value="\n".join(f"▫️ {p}" for p in dane[klucz]),
          inline=False,
      )
  teraz = int(datetime.now(timezone.utc).timestamp())
  embed.add_field(name="🚚  Kurier LSC", value=user.mention, inline=True)
  embed.add_field(name="🕒  Kiedy", value=f"<t:{teraz}:f>", inline=True)
  embed.set_footer(text="© 2026 Los Santos Customs  •  System Dostaw")
  return embed


class DostawaView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=300)
    self.firma: str | None = None

  @discord.ui.select(
      placeholder="Wybierz firmę",
      options=[
          discord.SelectOption(label=nazwa, emoji=dane["emoji"])
          for nazwa, dane in FIRMY_DOSTAW.items()
      ],
  )
  async def wybor(
      self, interaction: discord.Interaction, select: discord.ui.Select
  ):
    self.firma = select.values[0]
    for opcja in select.options:
      opcja.default = opcja.value == self.firma
    # Podgląd: widzi go tylko osoba zgłaszająca
    await interaction.response.edit_message(
        content="👀 Podgląd dostawy. Kliknij **Opublikuj**, aby wysłać.",
        embed=zbuduj_embed_dostawy(self.firma, interaction.user),
        view=self,
    )

  @discord.ui.button(label="Opublikuj", style=discord.ButtonStyle.success)
  async def opublikuj(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not self.firma:
      await interaction.response.send_message(
          "❌ Najpierw wybierz firmę.", ephemeral=True
      )
      return
    self.stop()  # blokada podwójnego wysłania
    await interaction.response.defer()
    embed = zbuduj_embed_dostawy(self.firma, interaction.user)
    kwargs: dict = {
        "embed": embed,
        "allowed_mentions": discord.AllowedMentions.none(),
    }
    if LOGO_LSC_PATH.exists():
      embed.set_thumbnail(url="attachment://logolsc.png")
      kwargs["file"] = discord.File(LOGO_LSC_PATH, filename="logolsc.png")
    try:
      await interaction.channel.send(**kwargs)
    except discord.HTTPException:
      await interaction.edit_original_response(
          content="❌ Bot nie może wysłać wiadomości na tym kanale.",
          embed=None,
          view=None,
      )
      return
    await interaction.edit_original_response(
        content=f"✅ Opublikowano dostawę dla **{self.firma}**.",
        embed=None,
        view=None,
    )
    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "dostawa",
        f"Firma: {self.firma} | Kanał: <#{interaction.channel_id}>"
        + "".join(f" | {f.name}: {f.value}" for f in embed.fields[:2]),
    )

  @discord.ui.button(label="Anuluj", style=discord.ButtonStyle.secondary)
  async def anuluj(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    self.stop()
    await interaction.response.edit_message(
        content="Anulowano.", embed=None, view=None
    )


@bot.tree.command(name="dostawa", description="Zgłoś dostawę LSC dla firmy")
async def dostawa_cmd(interaction: discord.Interaction):
  if not moze_dodac_dostawe(interaction.user):
    await interaction.response.send_message(
        "❌ Dostawy mogą zgłaszać tylko Zarząd i Inżynierowie.", ephemeral=True
    )
    return
  embed = discord.Embed(
      title="🚚  Nowa dostawa LSC",
      description="Wybierz firmę, produkty uzupełnią się same.",
      color=KOLOR_LSC_CZERWONY,
  )
  await interaction.response.send_message(
      embed=embed, view=DostawaView(), ephemeral=True
  )


# ==============================================================================
# TRANSKRYPTY I LOGI TICKETÓW
# ==============================================================================
import base64
import html
import io
import secrets
from zoneinfo import ZoneInfo

KANAL_TRANSKRYPTY_ID = 1587637347057541210
try:
  STREFA = ZoneInfo("Europe/Warsaw")
except Exception:
  STREFA = timezone.utc
ADRES_STRONY = (os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")


async def log_ticketu(guild, kto, kanal, akcja: str):
  if not guild:
    return
  ch = guild.get_channel(KANALY_LOGOW["tickety"][0])
  if not isinstance(ch, discord.TextChannel):
    return
  embed = discord.Embed(
      title=f"🎫  {akcja.upper()}",
      color=discord.Color.from_str("#2ECC71"),
      timestamp=datetime.now(timezone.utc),
  )
  embed.add_field(name="Ticket", value=f"`#{kanal.name}`", inline=True)
  embed.add_field(name="Wykonał", value=kto.mention, inline=True)
  embed.add_field(name="Kanał", value=kanal.mention, inline=True)
  try:
    await ch.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
  except discord.HTTPException as e:
    print(f"Błąd logu ticketu: {e}")


@bot.listen("on_interaction")
async def log_przejecia(interaction: discord.Interaction):
  custom_id = (interaction.data or {}).get("custom_id", "")
  if custom_id in ("lsc_tt_claim", "lsc_tt_raport_claim") and czy_zarzad(
      interaction.user
  ):
    await log_ticketu(
        interaction.guild, interaction.user, interaction.channel, "Ticket przejęty"
    )


MIESIACE = "sty lut mar kwi maj cze lip sie wrz paź lis gru".split()


def _data(d: datetime) -> str:
  d = d.astimezone(STREFA)
  return f"{d.day} {MIESIACE[d.month - 1]} {d.year}, {d:%H:%M}"


def _tekst_html(guild: discord.Guild, tekst: str) -> str:
  # Najpierw escape: treść od użytkowników nie może stać się kodem strony
  t = html.escape((tekst or "").replace("\u2800", ""))
  t = re.sub(r"[━═]{5,}", "\x00", t)
  bloki: list[str] = []

  def blok(m):
    bloki.append(f"<pre>{m.group(1).strip()}</pre>")
    return f"\x01{len(bloki) - 1}\x01"

  t = re.sub(r"```(?:\w+\n)?(.*?)```", blok, t, flags=re.S)

  def chip(nazwa: str, ident: str) -> str:
    return f'<span class="ping">{html.escape(nazwa)} <i>{ident}</i></span>'

  def osoba(m):
    u = guild.get_member(int(m.group(1)))
    return chip(f"@{u.display_name}" if u else "@poza serwerem", m.group(1))

  def rola(m):
    r = guild.get_role(int(m.group(1)))
    return chip(f"@{r.name}" if r else "@rola", m.group(1))

  def kanal(m):
    k = guild.get_channel(int(m.group(1)))
    return chip(f"#{k.name}" if k else "#kanał", m.group(1))

  def czas(m):
    return _data(datetime.fromtimestamp(int(m.group(1)), timezone.utc))

  t = re.sub(r"&lt;@!?(\d+)&gt;", osoba, t)
  t = re.sub(r"&lt;@&amp;(\d+)&gt;", rola, t)
  t = re.sub(r"&lt;#(\d+)&gt;", kanal, t)
  t = re.sub(r"&lt;t:(\d+)(?::\w)?&gt;", czas, t)
  t = re.sub(
      r"&lt;a?:(\w+):(\d+)&gt;",
      r'<img class="emoji" alt=":\1:" src="https://cdn.discordapp.com/emojis/\2.png">',
      t,
  )
  t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
  t = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", t)
  t = re.sub(r"(?m)^-# (.+)$", r"<small>\1</small>", t)
  t = re.sub(r"(?m)^# (.+)$", r"<h2>\1</h2>", t)
  t = re.sub(r"(?m)^#{2,3} (.+)$", r"<h3>\1</h3>", t)
  t = re.sub(r"(?m)^&gt; (.+)$", r"<blockquote>\1</blockquote>", t)
  t = re.sub(r"(</h2>|</h3>|</blockquote>)\n", r"\1", t)
  t = t.replace("\x00", "<hr>").strip().replace("\n", "<br>")
  return re.sub("\x01(\\d+)\x01", lambda m: bloki[int(m.group(1))], t)


STYL_TRANSKRYPTU = """
:root{color-scheme:dark}*{box-sizing:border-box}
body{margin:0;color:#e4e1ee;font:15px/1.6 system-ui,'Segoe UI',sans-serif;background:#09070f;
background-image:radial-gradient(ellipse at 50% 0,#2a1150 0,#09070f 60%);background-attachment:fixed}
header{display:grid;grid-template-columns:1fr auto 1fr;gap:16px;align-items:start;padding:26px 30px;
background:#120d1fee;border-bottom:2px solid #8b5cf6;border-radius:0 0 18px 18px}
.logo{font-size:20px;font-weight:800;color:#fff}.logo small{display:block;font-size:11px;letter-spacing:.2em;color:#a78bfa}
.mid{text-align:center}.right{text-align:right}
.lab{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#9d93b8}
.big{font-size:23px;font-weight:800;color:#fff}
.wrap{max-width:920px;margin:auto;padding:24px 16px}
.info{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}
.info div{background:#15101f;border:1px solid #2d2344;border-radius:12px;padding:12px 14px;overflow-wrap:anywhere}
.people{margin:12px 0 24px;background:#15101f;border:1px solid #2d2344;border-radius:12px;padding:12px 14px}
.msg{display:flex;gap:16px;padding:11px 0;overflow-wrap:anywhere}
.av{width:42px;height:42px;border-radius:50%;flex:none}.body{flex:1;min-width:0}
.who{font-weight:700;color:#fff}.time,.uid{font-size:12px;color:#8f86a8;margin-left:8px}
.bot{background:#7c3aed;color:#fff;border-radius:4px;font-size:10px;font-weight:700;padding:2px 6px;margin-left:8px}
.emb{background:#15101f;border:1px solid #2d2344;border-left:4px solid;border-radius:12px;padding:16px;margin-top:8px}
.title{font-size:20px;font-weight:800;color:#fff}
.field{margin-top:12px}.field b.name{display:block;color:#fff}
.ping{background:#3b2370;color:#e3d7ff;border-radius:5px;padding:1px 6px;white-space:nowrap}
.ping i{font-style:normal;font-size:11px;color:#b9a3f0}
pre{white-space:pre-wrap;background:#0c0915;border:1px solid #2d2344;border-radius:10px;padding:12px 16px}
code{background:#0c0915;border-radius:4px;padding:1px 5px}
blockquote{margin:4px 0;padding-left:10px;border-left:3px solid #5b4a82}
h2,h3{margin:6px 0;color:#fff}h2{font-size:21px}h3{font-size:16px}small{color:#9d93b8}
hr{border:0;border-top:1px solid #2d2344}.emoji{height:1.3em;vertical-align:middle}
.btn{display:inline-block;background:#2d2344;border-radius:8px;padding:6px 14px;margin:8px 6px 0 0;font-size:13px}
img.att{display:block;max-width:100%;border-radius:10px;margin-top:8px}
.file{display:inline-block;background:#15101f;border:1px solid #2d2344;border-radius:8px;padding:8px 12px;margin-top:6px}
footer{text-align:center;color:#8f86a8;font-size:12px;padding:24px}
@media(max-width:640px){header{grid-template-columns:1fr}.mid,.right{text-align:left}}
"""


async def zbuduj_transkrypt(kanal, info: list[tuple[str, str]]) -> tuple[str, list]:
  guild = kanal.guild
  wiadomosci = [m async for m in kanal.history(limit=2000, oldest_first=True)]
  dane = dict(info)
  wolne = 5 * 1024 * 1024  # limit zdjęć zapisanych w środku pliku
  osoby: dict[int, str] = {}
  przejal = "nikt"
  bloki = []
  for m in wiadomosci:
    autor = m.author
    if not autor.bot:
      osoby[autor.id] = autor.display_name
    czesci = [f"<div>{_tekst_html(guild, m.content)}</div>"] if m.content else []
    for e in m.embeds:
      kolor = f"#{e.color.value:06x}" if e.color else "#8b5cf6"
      srodek = f'<div class="lab">{html.escape(e.author.name)}</div>' if e.author.name else ""
      if e.title:
        srodek += f'<div class="title">{_tekst_html(guild, e.title)}</div>'
      srodek += f"<div>{_tekst_html(guild, e.description or '')}</div>"
      for f in e.fields:
        znalezione = re.search(r"Przejęty przez <@!?(\d+)>", f.value or "")
        if znalezione:
          u = guild.get_member(int(znalezione.group(1)))
          przejal = f"{u.display_name if u else 'poza serwerem'} ({znalezione.group(1)})"
        srodek += (
            f'<div class="field"><b class="name">{_tekst_html(guild, f.name or "")}</b>'
            f"{_tekst_html(guild, f.value or '')}</div>"
        )
      if e.footer.text:
        srodek += f"<hr><small>{_tekst_html(guild, e.footer.text)}</small>"
      czesci.append(f'<div class="emb" style="border-left-color:{kolor}">{srodek}</div>')
    for rzad in m.components:
      for element in getattr(rzad, "children", []):
        etykieta = getattr(element, "label", None)
        if etykieta:
          czesci.append(f'<span class="btn">{html.escape(etykieta)}</span>')
    for a in m.attachments:
      nazwa = html.escape(a.filename)
      typ = (a.content_type or "").split(";")[0]
      if typ in ("image/png", "image/jpeg", "image/gif", "image/webp") and a.size <= wolne:
        try:
          b64 = base64.b64encode(await a.read()).decode()
          wolne -= a.size
          czesci.append(f'<img class="att" alt="{nazwa}" src="data:{typ};base64,{b64}">')
          continue
        except discord.HTTPException:
          pass
      czesci.append(f'<div class="file">📎 {nazwa} (pliku nie zapisano w archiwum)</div>')
    znacznik = '<span class="bot">BOT</span>' if autor.bot else ""
    bloki.append(
        f'<div class="msg"><img class="av" alt="" src="{html.escape(autor.display_avatar.url)}">'
        f'<div class="body"><span class="who">{html.escape(autor.display_name)}</span>{znacznik}'
        f'<span class="time">{_data(m.created_at)}</span><span class="uid">ID {autor.id}</span>'
        f'{"".join(czesci)}</div></div>'
    )

  wlasciciel_id = _wyciagnij_id_z_tekstu(getattr(kanal, "topic", None) or "")
  wlasciciel = html.escape(dane.get("Otworzył", "brak danych"))
  if wlasciciel_id:
    wlasciciel += f" • ID {wlasciciel_id}"
  kafle = [
      ("Ticket", f"#{kanal.name}"),
      ("Otwarto", dane.get("Otwarto", "")),
      ("Zamknięto", dane.get("Zamknięto", "")),
      ("Przejął", przejal),
      ("Zamknął", dane.get("Zamknął", "")),
      ("ID kanału", str(kanal.id)),
  ]
  siatka = "".join(
      f'<div><span class="lab">{html.escape(k)}</span><br>{html.escape(v)}</div>'
      for k, v in kafle
  )
  uczestnicy = " ".join(
      f'<span class="ping">{html.escape(n)} <i>{i}</i></span>' for i, n in osoby.items()
  )
  strona = (
      '<!doctype html><html lang="pl"><head><meta charset="utf-8">'
      '<meta name="viewport" content="width=device-width,initial-scale=1">'
      f"<title>Transkrypt #{html.escape(kanal.name)}</title><style>{STYL_TRANSKRYPTU}</style></head><body>"
      '<header><div class="logo">LOS SANTOS CUSTOMS<small>OSLOROLEPLAY</small></div>'
      f'<div class="mid"><div class="lab">Kategoria</div><div class="big">{html.escape(dane.get("Kategoria", "Ticket"))}</div>'
      f"<div>Właściciel: {wlasciciel}</div></div>"
      f'<div class="right"><div class="lab">Ilość wiadomości</div><div class="big">{len(wiadomosci)}</div></div></header>'
      f'<div class="wrap"><div class="info">{siatka}</div>'
      f'<div class="people"><span class="lab">Uczestnicy</span><br>{uczestnicy or "brak"}</div>'
      f'{"".join(bloki)}<footer>Los Santos Customs • Automatyczne archiwum</footer></div></body></html>'
  )
  return strona, wiadomosci


def _zapisz_transkrypt_sync(token: str, strona: str) -> bool:
  if not (SUPABASE_URL and SUPABASE_KEY and ADRES_STRONY):
    return False
  dane = [{
      "id": f"t-{token}",
      "state": {"html": strona},
      "updated_at": datetime.now(timezone.utc).isoformat(),
  }]
  req = urllib.request.Request(
      f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLE}",
      data=json.dumps(dane).encode("utf-8"),
      headers={
          "apikey": SUPABASE_KEY,
          "Authorization": f"Bearer {SUPABASE_KEY}",
          "Content-Type": "application/json",
          "Prefer": "return=minimal",
      },
      method="POST",
  )
  try:
    with urllib.request.urlopen(req, timeout=20):
      return True
  except Exception as e:
    print(f"Błąd zapisu transkryptu: {e}")
    return False


@app.route("/transkrypt/<token>")
def pokaz_transkrypt(token: str):
  if not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", token):
    return "Nie znaleziono", 404
  zapytanie = urllib.parse.urlencode({"id": f"eq.t-{token}", "select": "state"})
  req = urllib.request.Request(
      f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLE}?{zapytanie}",
      headers={"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"},
  )
  try:
    with urllib.request.urlopen(req, timeout=15) as resp:
      strona = json.loads(resp.read())[0]["state"]["html"]
  except Exception:
    return "Nie znaleziono transkryptu", 404
  return strona, 200, {
      "Content-Type": "text/html; charset=utf-8",
      "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data: https://cdn.discordapp.com",
      "X-Robots-Tag": "noindex",
  }


async def usun_ticket(kanal, kto, *, reason: str) -> bool:
  """Zapisuje transkrypt i dopiero potem usuwa kanał."""
  temat = getattr(kanal, "topic", None) or ""
  if not temat.startswith("Ticket "):
    # Starsze kanały pracowników też archiwizujemy, tylko bez DM do autora
    autor = await znajdz_autora_ticketu(kanal, None)
  else:
    autor = kanal.guild.get_member(_wyciagnij_id_z_tekstu(temat) or 0)
  guild = kanal.guild
  logi = guild.get_channel(KANAL_TRANSKRYPTY_ID)
  teraz = datetime.now(STREFA)
  kategoria = temat.split("|")[0].replace("Ticket ", "").strip().title() or "Ticket"
  info = [
      ("Kategoria", kategoria),
      ("Otworzył", autor.display_name if autor else "brak danych"),
      ("Otwarto", kanal.created_at.astimezone(STREFA).strftime("%d.%m.%Y %H:%M")),
      ("Zamknięto", teraz.strftime("%d.%m.%Y %H:%M")),
      ("Zamknął", kto.display_name),
  ]
  try:
    if not isinstance(logi, discord.TextChannel):
      raise RuntimeError("brak kanału transkryptów")
    strona, _ = await zbuduj_transkrypt(kanal, info)
    token = secrets.token_urlsafe(24)
    link = None
    if await asyncio.to_thread(_zapisz_transkrypt_sync, token, strona):
      link = f"{ADRES_STRONY}/transkrypt/{token}"

    def plik():
      return discord.File(io.BytesIO(strona.encode("utf-8")), filename=f"transkrypt-{kanal.name}.html")

    def widok():
      v = discord.ui.View(timeout=None)
      if link:
        v.add_item(discord.ui.Button(label="Otwórz transkrypt", url=link, emoji="📄"))
      return v

    embed = discord.Embed(
        title="🔒  TICKET ZAMKNIĘTY",
        description=f"Archiwum kanału `#{kanal.name}`",
        color=discord.Color.from_str("#C0392B"),
        timestamp=datetime.now(timezone.utc),
    )
    for k, v in info:
      embed.add_field(name=k, value=v, inline=True)
    embed.set_footer(text="Los Santos Customs  •  Archiwum")
    await logi.send(embed=embed, file=plik(), view=widok())
  except Exception as e:
    print(f"Błąd archiwizacji {kanal.name}: {e!r}")
    try:
      await kanal.send("⚠️ Nie udało się zapisać transkryptu, więc **kanał nie został usunięty**.")
    except discord.HTTPException:
      pass
    return False

  if autor and not autor.bot and temat.startswith("Ticket "):
    dm = discord.Embed(
        title="📁  Twoje zgłoszenie zostało zarchiwizowane",
        description=(
            f"Dzień dobry, **{autor.display_name}**.\n\n"
            "Dziękujemy za kontakt z Zarządem **Los Santos Customs**. Zgłoszenie"
            " zostało zamknięte, a poniżej znajdziesz jego podsumowanie oraz"
            " pełny zapis rozmowy."
        ),
        color=discord.Color.from_str("#C0392B"),
        timestamp=datetime.now(timezone.utc),
    )
    for k, v in info:
      dm.add_field(name=k, value=v, inline=True)
    dm.add_field(name="Ticket", value=f"`#{kanal.name}`", inline=True)
    ikona = guild.icon.url if guild.icon else None
    dm.set_author(name="LOS SANTOS CUSTOMS  •  OsloRP", icon_url=ikona)
    if ikona:
      dm.set_thumbnail(url=ikona)
    dm.set_footer(text="Centrum Obsługi LSC  •  Automatyczne archiwum")
    try:
      if link:
        await autor.send(embed=dm, view=widok())
      else:
        await autor.send(embed=dm, file=plik())
    except discord.HTTPException:
      pass  # wyłączone wiadomości prywatne
  await kanal.delete(reason=reason)
  return True


# >>> ZMIANY-LSC-START
# ==============================================================================
# ZMIANY LSC: dywaniki, info na ticketach, odznaki 00-09, Zastępca z 04
# Wklej CAŁY ten blok na końcu bota, tuż PRZED linią:  if __name__ == "__main__":
# ==============================================================================

# --- 1. ZAKRESY ODZNAK: Zastępca 02-04, Asystent 05-06 ---
ZAKRESY_ODZNAK = {"r_02_03": (2, 4), "r_04_06": (5, 6)}

for _s in STOPIE_HIERARCHIA + RECZNIE_RANGI_ODZNAK:
  _klucz = _s.get("badge_section_key") or _s.get("key")
  if _klucz in ZAKRESY_ODZNAK:
    _s["min_nr"], _s["max_nr"] = ZAKRESY_ODZNAK[_klucz]


# --- 2. NUMERY 00-09 ZAWSZE DWUCYFROWE ---
def nr2(numer) -> str:
  t = str(numer or "").strip().strip("[]")
  return str(int(t)).zfill(2) if t.isdecimal() and int(t) < 10 else t


def _popraw_stan(stan: dict) -> dict:
  """Poprawia też dane już zapisane w Supabase (zakresy, zera, odznaka 04)."""
  for sek in stan.get("kolejnosc", []):
    if sek.get("key") in ZAKRESY_ODZNAK:
      sek["min_nr"], sek["max_nr"] = ZAKRESY_ODZNAK[sek["key"]]
  wpisy = stan.setdefault("wpisy", {})
  for lista in wpisy.values():
    for w in lista:
      w["numer"] = nr2(w.get("numer"))
  czworki = [w for w in wpisy.get("r_04_06", []) if w["numer"] == "04"]
  if czworki:
    wpisy["r_04_06"] = [w for w in wpisy["r_04_06"] if w["numer"] != "04"]
    wpisy.setdefault("r_02_03", []).extend(czworki)
  return stan


_stare_wczytaj = wczytaj_stan_odznak
_stare_zapisz = zapisz_stan_odznak
_stary_nick = zbuduj_nick_pracownika
_stara_nazwa = zbuduj_nazwe_ticketu_odznaki
_stary_wolny = znajdz_pierwszy_wolny_numer_w_stopniu


def wczytaj_stan_odznak() -> dict:
  return _popraw_stan(_stare_wczytaj())


def zapisz_stan_odznak(stan: dict) -> None:
  _stare_zapisz(_popraw_stan(stan))


def zbuduj_nick_pracownika(numer: str | None, imie_nazwisko: str) -> str:
  return _stary_nick(nr2(numer) if numer else numer, imie_nazwisko)


def zbuduj_nazwe_ticketu_odznaki(numer: str, imie_nazwisko: str) -> str:
  return _stara_nazwa(nr2(numer), imie_nazwisko)


def znajdz_pierwszy_wolny_numer_w_stopniu(
    stan: dict, stopien: dict, wykluczone_numery: set[str] | None = None
) -> str | None:
  wolny = _stary_wolny(stan, stopien, wykluczone_numery)
  return nr2(wolny) if wolny is not None else None


def _znajdz_wpis_po_numerze(
    wpisy_map: dict[str, list[dict]], numer: str
) -> tuple[str | None, int | None, dict | None]:
  cel = nr2(numer)
  for sec_key, lista in wpisy_map.items():
    for idx, item in enumerate(lista):
      if nr2(item.get("numer")) == cel:
        return sec_key, idx, item
  return None, None, None


# --- 3. TICKETY: widoczna wiadomość, kto dodał osobę / zmienił nazwę ---
class ZmienNazweTicketuModal(discord.ui.Modal, title="Zmiana nazwy ticketu"):
  nowa_nazwa = discord.ui.TextInput(
      label="Nowa nazwa kanału / ticketu",
      placeholder="np. 162-xavier-malibu",
      required=True,
      max_length=80,
  )

  async def on_submit(self, interaction: discord.Interaction):
    kanal = interaction.channel
    if not czy_zarzad(interaction.user) or not isinstance(
        kanal, (discord.TextChannel, discord.Thread)
    ):
      await interaction.response.send_message("❌ Brak uprawnień.", ephemeral=True)
      return
    czysta = normalizuj_nazwe_ticketu(self.nowa_nazwa.value)
    if not czysta:
      await interaction.response.send_message(
          "❌ Podaj poprawną nazwę.", ephemeral=True
      )
      return
    # Discord czasem wstrzymuje zmianę nazwy (limit), więc odpowiadamy od razu
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
      await kanal.edit(name=czysta)
    except discord.HTTPException:
      await interaction.followup.send("❌ Nie udało się zmienić nazwy.", ephemeral=True)
      return
    await kanal.send(
        f"✏️ Zmieniono nazwę ticketu na **{czysta}** przez {interaction.user.mention}",
        allowed_mentions=discord.AllowedMentions.none(),
    )
    await log_ticketu(interaction.guild, interaction.user, kanal, "Zmieniono nazwę")
    await interaction.followup.send("✅ Gotowe.", ephemeral=True)


class DodajOsobeTicketModal(discord.ui.Modal, title="Dodaj osobę do ticketu"):
  osoba_input = discord.ui.TextInput(
      label="Osoba (ping lub ID użytkownika)",
      placeholder="np. 123456789012345678",
      required=True,
      max_length=120,
  )

  async def on_submit(self, interaction: discord.Interaction):
    kanal = interaction.channel
    if not czy_zarzad(interaction.user) or not isinstance(
        kanal, (discord.TextChannel, discord.Thread)
    ):
      await interaction.response.send_message("❌ Brak uprawnień.", ephemeral=True)
      return
    members = wyodrebnij_wielu_czlonkow(self.osoba_input.value, interaction.guild)
    if not members:
      await interaction.response.send_message(
          "❌ Nie znaleziono użytkownika (podaj ping lub ID).", ephemeral=True
      )
      return
    target = members[0]
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
      if isinstance(kanal, discord.Thread):
        await kanal.add_user(target)
      else:
        await kanal.set_permissions(
            target,
            view_channel=True,
            send_messages=True,
            read_message_history=True,
            attach_files=True,
        )
    except discord.HTTPException:
      await interaction.followup.send("❌ Nie udało się dodać osoby.", ephemeral=True)
      return
    # Dodana osoba dostaje ping, żeby wiedziała o tickecie
    await kanal.send(
        f"➕ Dodano {target.mention} do ticketu przez {interaction.user.mention}",
        allowed_mentions=discord.AllowedMentions(
            users=[target], roles=False, everyone=False
        ),
    )
    await log_ticketu(interaction.guild, interaction.user, kanal, "Dodano osobę")
    await interaction.followup.send("✅ Gotowe.", ephemeral=True)


# --- 4. DYWANIKI ---
_stary_rodzaj_logu = rodzaj_logu


def rodzaj_logu(komenda: str) -> str | None:
  if komenda.lower() in ("dywanik", "ndywanik"):
    return "kadry"
  return _stary_rodzaj_logu(komenda)


async def wyslij_dywanik(
    interaction: discord.Interaction,
    komenda: str,
    osoby: str,
    powod: str | None,
    wzywa_zarzad: bool,
    kanal: discord.TextChannel | None,
):
  if not czy_zarzad(interaction.user) or not interaction.guild:
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może wzywać na dywanik.", ephemeral=True
    )
    return
  members = wyodrebnij_wielu_czlonkow(osoby, interaction.guild)
  if not members:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych osób. Wklej pingi `@osoba` lub ID.",
        ephemeral=True,
    )
    return
  docelowy = kanal or interaction.channel
  await interaction.response.defer(ephemeral=True)

  # Wzywający jest tylko w embedzie (bez powiadomienia)
  wzywa = (
      f"<@&{ROL_PING_ZARZAD_ID}>" if wzywa_zarzad else interaction.user.mention
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × DYWANIK",
      description=(
          ("📢 **Po spotkaniu zostają te osoby:**\n" if powod is None
             else "📢 **WEZWANIE NA DYWANIK**\n")
          +
          f"{LINIA_SZEROKA}\n"
          + "\n".join(f"🪪 · {format_ping_i_nick(m)}" for m in members)
          + (f"\n\n📝 · **Powód:** **{czysta_wartosc_kodu(powod)}**" if powod else "")
          + "\n\n"
          "📋 **DODATKOWE INFORMACJE**\n"
          f"{LINIA_SZEROKA}\n"
          f"👑 · **Wzywa:** {wzywa}"
      ),
      color=KOLOR_LSC_CZERWONY,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")
  wymus_max_szerokosc_embeda(embed)

  try:
    # Ghost ping wezwanych, tak jak przy plusach i minusach
    ping = await docelowy.send(
        content=zbuduj_pingi_pracownikow(members),
        allowed_mentions=discord.AllowedMentions(
            users=True, roles=False, everyone=False
        ),
    )
    asyncio.create_task(_usun_wiadomosc_po_czasie(ping))
    await docelowy.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
  except discord.HTTPException:
    await interaction.followup.send(
        "❌ Bot nie może wysłać wiadomości na tym kanale.", ephemeral=True
    )
    return

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      komenda,
      f"Wezwani: {' '.join(m.mention for m in members)} | Wzywa: {wzywa}"
      + (f" | Powód: `{czysta_wartosc_kodu(powod)}`" if powod else ""),
  )
  await interaction.followup.send(
      f"✅ Wysłano wezwanie na {docelowy.mention}.", ephemeral=True
  )


@bot.tree.command(name="dywanik", description="[Zarząd] Wezwij na dywanik")
@app_commands.describe(
    osoby="Pingi lub ID wzywanych osób",
    powod="Powód wezwania",
    wzywa="Kto wzywa",
    kanal="Kanał (domyślnie obecny)",
)
@app_commands.choices(
    wzywa=[
        app_commands.Choice(name="Ja", value="ja"),
        app_commands.Choice(name="Zarząd", value="zarzad"),
    ]
)
async def dywanik_cmd(
    interaction: discord.Interaction,
    osoby: str,
    powod: str,
    wzywa: app_commands.Choice[str],
    kanal: discord.TextChannel | None = None,
):
  await wyslij_dywanik(
      interaction, "dywanik", osoby, powod, wzywa.value == "zarzad", kanal
  )


@bot.tree.command(name="ndywanik", description="[Zarząd] Po spotkaniu zostają te osoby")
@app_commands.describe(
    osoby="Pingi lub ID osób, które zostają",
    kanal="Kanał (domyślnie obecny)",
)
async def ndywanik_cmd(
    interaction: discord.Interaction,
    osoby: str,
    kanal: discord.TextChannel | None = None,
):
  await wyslij_dywanik(interaction, "ndywanik", osoby, None, True, kanal)


# --- 5. /cofnij minus ---
cofnij_grupa = app_commands.Group(name="cofnij", description="[Zarząd] Cofanie kar")


@cofnij_grupa.command(name="minus", description="[Zarząd] Cofnij minus pracownikowi")
@app_commands.describe(
    osoba="Pracownik, któremu cofasz minusy",
    powod="Powód cofnięcia",
    ilosc="Liczba minusów do cofnięcia (domyślnie 1)",
)
async def cofnij_minus_cmd(
    interaction: discord.Interaction,
    osoba: discord.Member,
    powod: str,
    ilosc: app_commands.Range[int, 1, 3] = 1,
):
  if not czy_zarzad(interaction.user) or not interaction.guild:
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może cofać minusy.", ephemeral=True
    )
    return
  await interaction.response.defer(ephemeral=True)

  przed = sprawdz_obecny_poziom_minusa(osoba)
  ok, nowy, etykieta, status = await cofnij_minus_pracownikowi(
      interaction.guild, osoba, interaction.user, ilosc=ilosc
  )
  osoba_info = format_ping_i_nick(osoba)
  if not ok:
    await interaction.followup.send(
        f"⚠️ Nie cofnięto minusa dla {osoba_info}: **{status}**.", ephemeral=True
    )
    return

  powod_czysty = czysta_wartosc_kodu(powod)
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × COFNIĘCIE MINUSA",
      description=(
          "👤 **INFORMACJE O PRACOWNIKU**\n"
          f"{LINIA_SZEROKA}\n"
          f"🪪 · **Pracownik:** {osoba_info}\n"
          f"↩️ · **Cofnięto Minusów:** `{przed - nowy}`\n"
          f"🔻 · **Próg Minusów:** `{przed}/3` → **`{etykieta}`**\n"
          f"📝 · **Powód Cofnięcia:** **{powod_czysty}**\n\n"
          "📋 **DODATKOWE INFORMACJE**\n"
          f"{LINIA_SZEROKA}\n"
          f"👑 · **Cofnął:** {format_tylko_ping(interaction.user)}"
      ),
      color=KOLOR_LSC_ZIELONY,
      timestamp=datetime.now(timezone.utc),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")
  await wyslij_do_kanalu_pmp(
      interaction.guild,
      embed=embed,
      ghost_ping_content=zbuduj_pingi_pracownikow([osoba]),
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "cofnij minus",
      f"Osoba: {osoba_info} | Próg: `{przed}/3` -> `{etykieta}` | Powód:"
      f" `{powod_czysty}`",
  )
  await interaction.followup.send(
      f"✅ {status} dla {osoba_info}.", ephemeral=True
  )


bot.tree.add_command(cofnij_grupa)
# <<< ZMIANY-LSC-KONIEC


if __name__ == "__main__":
  keep_alive()
  token = os.getenv("DISCORD_TOKEN") or ""
  if not token:
    raise RuntimeError(
        "Brak zmiennej środowiskowej DISCORD_TOKEN! Ustaw ją w pliku .env lub"
        " w ustawieniach hostingu."
    )
  bot.run(token)
