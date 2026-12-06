import asyncio
from datetime import datetime
import json
import os
from pathlib import Path
import re
from threading import Thread
import unicodedata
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
# 2. KONFIGURACJA LSC (OSLORP)
# ==============================================================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Role Zarządu LSC (tickety + zatwierdzanie plusów od Inż. + "Cofnij minus" + odznaki)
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

# Kategoria na której otwierają się wszystkie tickety
KATEGORIA_TICKETY_ID = 1104250599878430790

# Kanały docelowe LSC
KANAL_PLUSY_MINUSY_POCHWALY_ID = 1578914399874449540
KANAL_LOGI_KOMEND_ID = 1574058576064815256
KANAL_ODZNAKI_ID = 1579129256435523594

# Plik zapisu listy odznak i oczekujących zmian
PLIK_STANU_ODZNAK = Path("stan_odznak.json")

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
        "nazwa": "",
        "min_nr": 14,
        "max_nr": 29,
    },
    {
        "key": "r_1100855741126017226",
        "role_id": 1100855741126017226,
        "nazwa": "",
        "min_nr": 30,
        "max_nr": 49,
    },
    {
        "key": "r_1100855739586719904",
        "role_id": 1100855739586719904,
        "nazwa": "",
        "min_nr": 50,
        "max_nr": 69,
    },
    {
        "key": "r_1212508173269737512",
        "role_id": 1212508173269737512,
        "nazwa": "",
        "min_nr": 70,
        "max_nr": 98,
    },
    {
        "key": "r_1100855942725251112",
        "role_id": 1100855942725251112,
        "nazwa": "",
        "min_nr": 99,
        "max_nr": 148,
    },
    {
        "key": "r_1100855989256863764",
        "role_id": 1100855989256863764,
        "nazwa": "",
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

# Role minusów (-1/3 .. -3/3)
ROLE_MINUSOW: list[tuple[int, str, int]] = [
    (1, "-1/3", 1112439531505987665),
    (2, "-2/3", 1112439530499362876),
    (3, "-3/3", 1112439529538863245),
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


async def wyslij_log_komendy(
    guild: discord.Guild | None,
    wywolujacy: discord.Member,
    komenda: str,
    szczegoly: str,
):
  if not guild:
    return
  ch = guild.get_channel(KANAL_LOGI_KOMEND_ID)
  if isinstance(ch, discord.TextChannel):
    embed = discord.Embed(
        title="🛠️ LOG KOMENDY • LSC (OSLORP)",
        description=szczegoly,
        color=KOLOR_LSC_FIOLET,
        timestamp=datetime.now(),
    )
    embed.add_field(name="👑 Użył", value=wywolujacy.mention, inline=True)
    embed.add_field(name="⌨️ Komenda", value=f"`{komenda}`", inline=True)
    embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × Logi Komend")
    wymus_max_szerokosc_embeda(embed)
    try:
      await ch.send(
          embed=embed,
          allowed_mentions=discord.AllowedMentions.none(),
      )
    except Exception as e:
      print(f"Błąd wysyłania logu komendy: {e}")


async def nadaj_kolejny_plus_pracownikowi(
    guild: discord.Guild,
    pracownik: discord.Member,
    nadajacy: discord.Member,
) -> tuple[bool, int, str]:
  user_role_ids = {r.id for r in pracownik.roles}
  obecny_poziom = sprawdz_obecny_poziom_plusa(pracownik)

  if obecny_poziom >= 20:
    return False, 20, "Limit 20/20 plusów osiągnięty"

  nowy_poziom = obecny_poziom + 1
  nowa_rola_id = dict(ROLE_PLUSOW)[nowy_poziom]
  nowa_rola = guild.get_role(nowa_rola_id)
  if not nowa_rola:
    return (
        False,
        obecny_poziom,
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
          reason=f"Zmiana plusa na {nowy_poziom}+ przez {nadajacy.display_name}",
      )
    if nowa_rola not in pracownik.roles:
      await pracownik.add_roles(
          nowa_rola,
          reason=f"Nadanie plusa {nowy_poziom}+ przez {nadajacy.display_name}",
      )
  except discord.Forbidden:
    return False, obecny_poziom, "Brak uprawnień bota do zmiany ról"

  return True, nowy_poziom, f"Nadano {nowy_poziom}+"


async def nadaj_kolejny_minus_pracownikowi(
    guild: discord.Guild,
    pracownik: discord.Member,
    nadajacy: discord.Member,
) -> tuple[bool, int, str, str]:
  user_role_ids = {r.id for r in pracownik.roles}
  obecny_poziom = 0
  obecna_etykieta = "0/3"
  for poziom, etykieta, role_id in ROLE_MINUSOW:
    if role_id in user_role_ids and poziom > obecny_poziom:
      obecny_poziom = poziom
      obecna_etykieta = etykieta

  if obecny_poziom >= 3:
    return (
        False,
        3,
        "-3/3",
        "Pracownik posiada już maksymalny próg -3/3 minusów",
    )

  nowy_poziom = obecny_poziom + 1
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
          reason=f"Zmiana minusa na {nowa_etykieta} przez {nadajacy.display_name}",
      )
    if nowa_rola not in pracownik.roles:
      await pracownik.add_roles(
          nowa_rola,
          reason=f"Nadanie minusa {nowa_etykieta} przez {nadajacy.display_name}",
      )
  except discord.Forbidden:
    return (
        False,
        obecny_poziom,
        obecna_etykieta,
        "Brak uprawnień bota do zmiany ról",
    )

  return True, nowy_poziom, nowa_etykieta, f"Nadano {nowa_etykieta}"


async def cofnij_minus_pracownikowi(
    guild: discord.Guild,
    pracownik: discord.Member,
    zarzadzajacy: discord.Member,
) -> tuple[bool, int, str, str]:
  user_role_ids = {r.id for r in pracownik.roles}
  obecny_poziom = 0
  for poziom, _, role_id in ROLE_MINUSOW:
    if role_id in user_role_ids and poziom > obecny_poziom:
      obecny_poziom = poziom

  if obecny_poziom <= 0:
    return False, 0, "0/3", "Pracownik nie posiada żadnego minusa"

  nowy_poziom = obecny_poziom - 1
  nowa_etykieta = "0/3" if nowy_poziom == 0 else f"-{nowy_poziom}/3"
  nowa_rola: discord.Role | None = None
  if nowy_poziom > 0:
    nowa_rola_id = next(
        rid for p, _, rid in ROLE_MINUSOW if p == nowy_poziom
    )
    nowa_rola = guild.get_role(nowa_rola_id)
    if not nowa_rola:
      return (
          False,
          obecny_poziom,
          f"-{obecny_poziom}/3",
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
          reason=f"Cofnięcie minusa do {nowa_etykieta} przez {zarzadzajacy.display_name}",
      )
    if nowa_rola and nowa_rola not in pracownik.roles:
      await pracownik.add_roles(
          nowa_rola,
          reason=f"Ustawienie minusa {nowa_etykieta} przez {zarzadzajacy.display_name}",
      )
  except discord.Forbidden:
    return (
        False,
        obecny_poziom,
        f"-{obecny_poziom}/3",
        "Brak uprawnień bota do zmiany ról",
    )

  return True, nowy_poziom, nowa_etykieta, f"Cofnięto do {nowa_etykieta}"


async def nadaj_kolejna_pochwale_pracownikowi(
    guild: discord.Guild,
    pracownik: discord.Member,
    nadajacy: discord.Member,
) -> tuple[bool, int, str, bool, int, str]:
  user_role_ids = {r.id for r in pracownik.roles}
  obecny_poziom = 0
  obecna_etykieta = "0/2"
  for poziom, etykieta, role_id in ROLE_POCHWAL:
    if role_id in user_role_ids and poziom > obecny_poziom:
      obecny_poziom = poziom
      obecna_etykieta = etykieta

  if obecny_poziom >= 2:
    return (
        False,
        2,
        "2/2",
        False,
        0,
        "Pracownik posiada już maksymalny poziom pochwał 2/2",
    )

  nowy_poziom = obecny_poziom + 1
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
        False,
        0,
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
          reason=f"Zmiana pochwały na {nowa_etykieta} przez {nadajacy.display_name}",
      )
    if nowa_rola not in pracownik.roles:
      await pracownik.add_roles(
          nowa_rola,
          reason=f"Nadanie pochwały {nowa_etykieta} przez {nadajacy.display_name}",
      )
  except discord.Forbidden:
    return (
        False,
        obecny_poziom,
        obecna_etykieta,
        False,
        0,
        "Brak uprawnień bota do zmiany ról pochwał",
    )

  dodano_plusa = False
  stan_plusow = 0
  info_plusa = ""
  if nowy_poziom == 2:
    dodano_plusa, stan_plusow, info_plusa = (
        await nadaj_kolejny_plus_pracownikowi(guild, pracownik, nadajacy)
    )

  return (
      True,
      nowy_poziom,
      nowa_etykieta,
      dodano_plusa,
      stan_plusow,
      info_plusa,
  )


# ==============================================================================
# 4. PRZYCISKI POD PLUSAMI OD INŻ. ORAZ POD MINUSAMI (TYLKO ZARZĄD LSC)
# ==============================================================================
class PotwierdzPlusInzView(discord.ui.View):

  def __init__(self, target_ids: list[int] | None = None):
    super().__init__(timeout=None)
    self.target_ids = target_ids or []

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

    wyniki: list[str] = []
    nadano_liczba = 0
    limit_liczba = 0
    inne_liczba = 0

    for uid in ids:
      member = interaction.guild.get_member(uid)
      if not member:
        try:
          member = await interaction.guild.fetch_member(uid)
        except discord.NotFound:
          member = None
      if not member:
        inne_liczba += 1
        wyniki.append(f"❓ · ID `{uid}` — brak na serwerze")
        continue

      poprzedni_stan = sprawdz_obecny_poziom_plusa(member)
      ok, stan, status = await nadaj_kolejny_plus_pracownikowi(
          interaction.guild, member, interaction.user
      )
      if ok:
        nadano_liczba += 1
        dopisek_max = " (**osiągnięto limit 20/20!**)" if stan >= 20 else ""
        wyniki.append(
            f"✅ · {format_ping_i_nick(member)} — `{poprzedni_stan}/20` →"
            f" **`{stan}/20`**{dopisek_max}"
        )
      elif stan >= 20:
        limit_liczba += 1
        wyniki.append(
            f"⭐ · {format_ping_i_nick(member)} — **już limit `20/20`**"
            " (pominięto)"
        )
      else:
        inne_liczba += 1
        wyniki.append(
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
          f"📊 · **Podsumowanie:** przyznano **`{nadano_liczba}`**,"
          f" limit `20/20`: **`{limit_liczba}`**"
          + (f", inne/brak: **`{inne_liczba}`**" if inne_liczba else "")
      )
      status_blok = (
          f"✅ · **Zatwierdził:** {format_tylko_ping(interaction.user)}\n"
          f"{podsumowanie_licznikow}\n"
          + "\n".join(wyniki)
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
        "Zatwierdzono plusy od Inż.: " + "; ".join(wyniki),
    )
    await interaction.response.send_message(
        "✅ Zatwierdzono plusy:\n" + "\n".join(wyniki),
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

    ids_do_cofniecia = self.target_ids
    if not ids_do_cofniecia and interaction.message and interaction.message.embeds:
      tekst_embeda = interaction.message.embeds[0].description or ""
      sekcja_pracownikow = tekst_embeda.split("📋 **DODATKOWE INFORMACJE**")[0]
      ids_do_cofniecia = []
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

    wyniki: list[str] = []
    for uid in ids_do_cofniecia:
      member = interaction.guild.get_member(uid)
      if not member:
        try:
          member = await interaction.guild.fetch_member(uid)
        except discord.NotFound:
          member = None
      if not member:
        wyniki.append(f"• ID `{uid}` — brak na serwerze")
        continue

      ok, _, nowa_etykieta, status = await cofnij_minus_pracownikowi(
          interaction.guild, member, interaction.user
      )
      if ok:
        wyniki.append(
            f"• {format_ping_i_nick(member)} — **{status}** (obecnie `{nowa_etykieta}`)"
        )
      else:
        wyniki.append(f"• {format_ping_i_nick(member)} — {status}")

    button.disabled = True
    button.label = f"Cofnięto minus ({interaction.user.display_name[:16]})"
    if interaction.message:
      try:
        await interaction.message.edit(view=self)
      except Exception:
        pass

    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "przycisk: cofnij_minus",
        "Cofnięto minus dla: " + "; ".join(wyniki),
    )
    await interaction.response.send_message(
        "✅ Wynik cofnięcia minusa:\n" + "\n".join(wyniki),
        ephemeral=True,
    )


# ==============================================================================
# 5. SYSTEM TICKETÓW W KATEGORII 1104250599878430790
# ==============================================================================
def normalizuj_nazwe_ticketu(nazwa: str) -> str:
  return re.sub(r"[^a-z0-9\-_]+", "-", nazwa.lower()).strip("-")[:95]


def zbuduj_nazwe_ticketu_odznaki(numer: str, imie_nazwisko: str) -> str:
  """Buduje nazwę kanału ticketu w formacie np. 180-Marcin-podolog."""
  numer_czysty = re.sub(r"[^0-9A-Za-z]+", "", numer).strip()
  bez_znakow = unicodedata.normalize("NFKD", imie_nazwisko.strip())
  bez_diakrytykow = "".join(
      ch for ch in bez_znakow if not unicodedata.combining(ch)
  )
  slowa = [
      re.sub(r"[^A-Za-z0-9]+", "", tok)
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


class NadajJobOdznakaModal(
    discord.ui.Modal, title="Nadanie JOB, Odznaki i Nazwy Ticketu"
):
  numer_odznaki = discord.ui.TextInput(
      label="Numer odznaki (np. 180)",
      placeholder="np. 180",
      required=True,
      max_length=20,
  )
  imie_nazwisko = discord.ui.TextInput(
      label="Imię i nazwisko (np. Marcin podolog)",
      placeholder="np. Marcin podolog",
      required=True,
      max_length=80,
  )

  def __init__(self, panel_message: discord.Message | None = None):
    super().__init__()
    self.panel_message = panel_message

  async def on_submit(self, interaction: discord.Interaction):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może użyć przycisku **Nadaj job**.",
          ephemeral=True,
      )
      return
    if (
        not interaction.guild
        or not isinstance(
            interaction.channel, (discord.TextChannel, discord.Thread)
        )
        or not isinstance(interaction.user, discord.Member)
    ):
      await interaction.response.send_message(
          "❌ Ta akcja działa tylko na kanale lub wątku ticketu.",
          ephemeral=True,
      )
      return

    odznaka = self.numer_odznaki.value.strip().strip("[]")
    osoba_wpis = re.sub(r"\s+", " ", self.imie_nazwisko.value.strip())
    if not odznaka or not osoba_wpis:
      await interaction.response.send_message(
          "❌ Podaj poprawny **numer odznaki** oraz **imię i nazwisko**.",
          ephemeral=True,
      )
      return

    target = await znajdz_autora_ticketu(
        interaction.channel, self.panel_message or interaction.message
    )

    nadane_role: list[str] = []
    bledy_rol: list[str] = []

    if target:
      role_do_nadania: list[discord.Role] = []
      for rid in ROLE_JOB_RAPORT:
        rola = interaction.guild.get_role(rid)
        if rola:
          if rola not in target.roles:
            role_do_nadania.append(rola)
          nadane_role.append(rola.mention)
        else:
          bledy_rol.append(f"`{rid}` (brak roli)")
      if role_do_nadania:
        try:
          await target.add_roles(
              *role_do_nadania,
              reason=(
                  f"Nadanie JOB (odznaka {odznaka}) przez"
                  f" {interaction.user.display_name}"
              ),
          )
        except discord.Forbidden:
          bledy_rol.append("Brak uprawnień bota do nadania ról")
    else:
      bledy_rol.append("Nie znaleziono pracownika na tym tickecie")

    # 1. Wiadomość na tickecie
    await interaction.channel.send(
        content=f"# Nowa Odznaka {odznaka}",
        allowed_mentions=discord.AllowedMentions(
            users=False, roles=False, everyone=False
        ),
    )

    # 2. Dodanie na listę odznak (jak /nadajodznake)
    _, msg_odznaka, _ = await dodaj_odznake_do_listy(
        guild=interaction.guild,
        zarzadzajacy=interaction.user,
        numer_czysty=odznaka,
        osoba_czysty=osoba_wpis,
        zrodlo_komendy="nadaj_job -> nadajodznake",
        wskazany_czlonek=target,
    )

    # 3. Zmiana nazwy ticketu na np. 180-Marcin-podolog
    nowa_nazwa_ticketu = zbuduj_nazwe_ticketu_odznaki(odznaka, osoba_wpis)
    info_nazwa = ""
    try:
      await interaction.channel.edit(name=nowa_nazwa_ticketu)
      info_nazwa = f"✏️ Zmieniono nazwę ticketu na **`{nowa_nazwa_ticketu}`**."
    except discord.Forbidden:
      info_nazwa = (
          f"⚠️ Nie udało się zmienić nazwy na `{nowa_nazwa_ticketu}`"
          " (brak uprawnień)."
      )
    except Exception as e:
      info_nazwa = f"⚠️ Błąd zmiany nazwy ticketu: `{e}`"

    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "nadaj_job",
        (
            f"Odznaka: `{odznaka}` | Osoba: `{osoba_wpis}` | Ticket:"
            f" `{nowa_nazwa_ticketu}` | Role:"
            f" `{', '.join(str(r) for r in ROLE_JOB_RAPORT)}`"
        ),
    )

    podsumowanie_rol = (
        ", ".join(nadane_role) if nadane_role else "brak nadanych ról"
    )
    info_blad = f"\n⚠️ Uwaga: {'; '.join(bledy_rol)}" if bledy_rol else ""
    await interaction.response.send_message(
        f"✅ Wysłano **`# Nowa Odznaka {odznaka}`** oraz przetworzono role JOB"
        f" ({podsumowanie_rol}).\n{msg_odznaka}\n{info_nazwa}{info_blad}",
        ephemeral=True,
    )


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
      await channel.delete(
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
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może przejąć ticket.", ephemeral=True
      )
      return

    button.disabled = True
    button.label = f"Przejęty: {interaction.user.display_name[:20]}"
    button.style = discord.ButtonStyle.success

    if interaction.message and interaction.message.embeds:
      embed = interaction.message.embeds[0].copy()
      embed.color = KOLOR_LSC_ZIELONY
      autor_id = _wyciagnij_id_z_tekstu(
          embed.footer.text if embed.footer else None
      )
      dopisek_autor = f" | Autor ID: {autor_id}" if autor_id else ""
      embed.set_footer(
          text=(
              f"OSLORP • LSC • Przejął: {interaction.user.display_name}{dopisek_autor}"
          )
      )
      wymus_max_szerokosc_embeda(embed)
      await interaction.message.edit(embed=embed, view=self)
    elif interaction.message:
      await interaction.message.edit(view=self)

    await interaction.response.send_message(
        f"✅ {interaction.user.mention} przejął ten raport.", ephemeral=False
    )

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
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może przejąć ticket.", ephemeral=True
      )
      return

    button.disabled = True
    button.label = f"Przejęty: {interaction.user.display_name[:20]}"
    button.style = discord.ButtonStyle.success

    if interaction.message and interaction.message.embeds:
      embed = interaction.message.embeds[0].copy()
      embed.color = KOLOR_LSC_ZIELONY
      autor_id = _wyciagnij_id_z_tekstu(
          embed.footer.text if embed.footer else None
      )
      dopisek_autor = f" | Autor ID: {autor_id}" if autor_id else ""
      embed.set_footer(
          text=(
              f"OSLORP • LSC • Przejął: {interaction.user.display_name}{dopisek_autor}"
          )
      )
      wymus_max_szerokosc_embeda(embed)
      await interaction.message.edit(embed=embed, view=self)
    elif interaction.message:
      await interaction.message.edit(view=self)

    await interaction.response.send_message(
        f"✅ {interaction.user.mention} przejął ten ticket.", ephemeral=False
    )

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


async def utworz_ticket_lsc(
    interaction: discord.Interaction,
    kategoria_key: str,
    imie_nazwisko_ic: str | None = None,
):
  guild = interaction.guild
  if not guild or not isinstance(interaction.user, discord.Member):
    await interaction.response.send_message(
        "❌ Akcja dostępna tylko na serwerze.", ephemeral=True
    )
    return

  category = guild.get_channel(KATEGORIA_TICKETY_ID)
  if not isinstance(category, discord.CategoryChannel):
    await interaction.response.send_message(
        f"❌ Nie znaleziono kategorii ticketów o ID `{KATEGORIA_TICKETY_ID}`.",
        ephemeral=True,
    )
    return

  await interaction.response.defer(ephemeral=True)

  if kategoria_key == "raport":
    prefiks = "raport"
    tytul = "✦ LSC | OsloRP × TICKET RAPORT"
    opis = (
        f"Witaj {format_tylko_nick(interaction.user)}!\n\n"
        "📌 **Wyślij tutaj zrzut ekranu przyjętego podania!**\n"
        "🏷️ **Wpisz `!odznaka`, aby wyświetlić więcej informacji!**\n\n"
        "**Wzór na raporty:**\n"
        "```text\n"
        "Data:\n"
        "Godzina rozpoczęcia służby:\n"
        "Godzina zakończenia służby:\n"
        "Suma:\n"
        "Suma tygodniowa:\n"
        "```"
    )
    kolor = KOLOR_LSC_ZIELONY
    panel_view: discord.ui.View = PanelRaportuTicketuView()
  elif kategoria_key == "skarga":
    prefiks = "skarga"
    tytul = "✦ LSC | OsloRP × SKARGA / INNE ZGŁOSZENIE"
    opis = (
        f"Witaj {format_tylko_nick(interaction.user)}!\n\n"
        "**Skarga — zastosuj się do wzoru:**\n"
        "> **Data:** *kiedy wydarzyła się zgłaszana sytuacja*\n"
        "> **Osoba Zgłaszająca:** \n"
        "> **Osoba Zgłaszana:** \n"
        "> **Powód skargi:** `opis czego dotyczy skarga`\n"
        "> **Dowody SS / Klip:** "
    )
    kolor = KOLOR_LSC_CZERWONY
    panel_view = PanelAkcjiTicketuView()
  else:
    prefiks = "zarzad"
    tytul = "✦ LSC | OsloRP × KONTAKT ZARZĄD"
    opis = (
        f"Witaj {format_tylko_nick(interaction.user)}!\n\n"
        "👑 **Opisz dokładnie sprawę, z którą kontaktujesz się z Zarządem"
        " LSC.** Zarząd odpowie najszybciej jak to możliwe."
    )
    kolor = KOLOR_LSC_ZLOTO
    panel_view = PanelAkcjiTicketuView()

  overwrites: dict[
      discord.Role | discord.Member, discord.PermissionOverwrite
  ] = {
      guild.default_role: discord.PermissionOverwrite(view_channel=False),
      interaction.user: discord.PermissionOverwrite(
          view_channel=True,
          send_messages=True,
          read_message_history=True,
          attach_files=True,
      ),
      guild.me: discord.PermissionOverwrite(
          view_channel=True,
          send_messages=True,
          read_message_history=True,
          manage_channels=True,
          manage_permissions=True,
      ),
  }

  for role_id in ROLE_ZARZADU:
    zarzad_role = guild.get_role(role_id)
    if zarzad_role:
      overwrites[zarzad_role] = discord.PermissionOverwrite(
          view_channel=True,
          send_messages=True,
          read_message_history=True,
          attach_files=True,
      )

  baza_nazwy = (
      imie_nazwisko_ic if imie_nazwisko_ic else interaction.user.display_name
  )
  czysta_nazwa = normalizuj_nazwe_ticketu(f"{prefiks}-{baza_nazwy.lower()}")
  if not czysta_nazwa:
    czysta_nazwa = f"{prefiks}-{interaction.user.id}"

  temat_kanalu = f"Ticket {prefiks.upper()} | Autor ID: {interaction.user.id}"
  if imie_nazwisko_ic:
    temat_kanalu += f" | IC: {imie_nazwisko_ic}"

  try:
    kanal = await guild.create_text_channel(
        name=czysta_nazwa,
        topic=temat_kanalu[:1024],
        overwrites=overwrites,
        category=category,
        reason=f"Ticket LSC ({prefiks}) otwarty przez {interaction.user}",
    )
  except discord.Forbidden:
    await interaction.followup.send(
        "❌ Bot nie ma uprawnień do tworzenia kanałów w tej kategorii.",
        ephemeral=True,
    )
    return

  embed = discord.Embed(
      title=tytul,
      description=opis,
      color=kolor,
      timestamp=datetime.now(),
  )
  if kategoria_key == "raport" and imie_nazwisko_ic:
    embed.add_field(
        name="👤 Imię i nazwisko IC",
        value=f"```{imie_nazwisko_ic}```",
        inline=False,
    )
  embed.set_footer(
      text=(
          "OSLORP • LSC • Zarządzanie ticketem przyciskami poniżej |"
          f" Autor ID: {interaction.user.id}"
      )
  )
  wymus_max_szerokosc_embeda(embed)

  await kanal.send(
      content=f"🔔 <@&{ROL_PING_ZARZAD_ID}> | {interaction.user.mention}",
      embed=embed,
      view=panel_view,
      allowed_mentions=discord.AllowedMentions(
          roles=True, users=True, everyone=False
      ),
  )
  await interaction.followup.send(
      f"✅ Utworzono ticket: {kanal.mention}", ephemeral=True
  )


class WyborKategoriiTicketuSelect(discord.ui.Select):

  def __init__(self):
    options = [
        discord.SelectOption(
            label="Ticket Raport",
            description="Wpisz Imię i nazwisko IC oraz wyślij SS podania",
            value="raport",
            emoji="📋",
        ),
        discord.SelectOption(
            label="Skarga / Inne zgłoszenie",
            description="Wypełnij wzór skargi i załącz dowody SS / Klip",
            value="skarga",
            emoji="⚖️",
        ),
        discord.SelectOption(
            label="Kontakt Zarząd",
            description="Bezpośredni kontakt z Zarządem LSC",
            value="kontakt_zarzad",
            emoji="👑",
        ),
    ]
    super().__init__(
        placeholder="🔧 · Wybierz Interesującą Cię Kategorię!",
        min_values=1,
        max_values=1,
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
  opis = (
      "📋 *· Jeżeli chcesz **otworzyć** ticketa, to **wybierz** odpowiednią"
      " opcję z **menu poniżej**.*\n\n"
      "**Raporty**\n"
      "× [ 📋 ] × **Ticket Raport**\n"
      "↳ *Podaj **Imię i nazwisko IC** oraz wyślij zrzut ekranu potwierdzający"
      " przyjęcie podania!*\n"
      "× [ ⚖️ ] × **Skarga / Inne zgłoszenie**\n"
      "↳ *W tickecie zastosuj się do wzoru i dokładnie opisz zgłaszaną"
      " sytuację*\n\n"
      "**Zarząd**\n"
      "× [ 👑 ] × **Kontakt Zarząd**\n"
      "↳ *Kontakt z Zarządem LSC w sprawach organizacyjnych i kadrowych*"
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × TICKETY",
      description=opis,
      color=KOLOR_LSC_CZERWONY,
  )
  if BANNER_TICKETY_URL:
    embed.set_image(url=BANNER_TICKETY_URL)
  embed.set_footer(
      text="© 2026 🔧 LSC 🔧 | OsloRP × Panel Ticketów",
      icon_url=guild.icon.url if guild and guild.icon else None,
  )
  wymus_max_szerokosc_embeda(embed)
  return embed


# ==============================================================================
# 6. MODUŁ ZARZĄDZANIA LISTĄ ODZNAK (EMBedy BEZ PINGOWANIA)
# ==============================================================================
def _normalizuj_nazwe(tekst: str) -> str:
  bez_znakow = unicodedata.normalize("NFKD", tekst.lower())
  bez_diakrytykow = "".join(
      ch for ch in bez_znakow if not unicodedata.combining(ch)
  )
  return re.sub(r"[^a-z0-9]+", " ", bez_diakrytykow).strip()


def znajdz_osobe_na_dc(
    guild: discord.Guild | None, nazwa_osoby: str
) -> discord.Member | None:
  """Szuka członka serwera po nazwie (display_name, global_name, username)."""
  if not guild or not nazwa_osoby.strip():
    return None

  cel = _normalizuj_nazwe(nazwa_osoby)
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
  """Zwraca wpis w czystej formie tekstowej bez pingów."""
  numer = str(item.get("numer", "")).strip()
  osoba = str(item.get("osoba", "")).strip()
  return f"[{numer}] - {osoba}"


def parsuj_numer_i_osobe(tekst: str) -> tuple[str | None, str | None]:
  """Parsuje wpis w formacie np. '180 James Carter' lub '[180] James Carter'."""
  match = re.match(r"^\s*\[?(\d+)\]?\s+(.+?)\s*$", tekst.strip())
  if not match:
    return None, None
  return match.group(1).strip(), match.group(2).strip()


def parsuj_usuniecie_odznaki(tekst: str) -> tuple[str | None, str | None]:
  """Parsuje wpis typu '17 Martini Gusini', '-17 Martini Gusini' lub samo '17'."""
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
  """
  Odczytuje przypisaną rangę po numerze odznaki i zwraca:
  (tekst_rangi_bez_zakresu, role_id, wartosc_liczbowej_odznaki)
  """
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
  """Zwraca nagłówek sekcji jako ping roli (bez zakresów typu 00-01 czy 10-13)."""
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
  """Znajduje sekcję, której zakres odznak obejmuje dany numer."""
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


def wczytaj_stan_odznak() -> dict:
  if PLIK_STANU_ODZNAK.exists():
    try:
      dane = json.loads(PLIK_STANU_ODZNAK.read_text(encoding="utf-8"))
      if isinstance(dane, dict):
        return _migracja_starego_stanu(dane)
    except Exception:
      pass
  return _domyslny_stan_odznak()


def zapisz_stan_odznak(stan: dict) -> None:
  PLIK_STANU_ODZNAK.write_text(
      json.dumps(stan, ensure_ascii=False, indent=2), encoding="utf-8"
  )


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


async def synchronizuj_embed_odznak(
    guild: discord.Guild, stan: dict
) -> discord.Message | None:
  channel_id = stan.get("channel_id") or KANAL_ODZNAKI_ID
  ch = guild.get_channel(channel_id)
  if not isinstance(ch, discord.TextChannel):
    return None

  embed = zbuduj_embed_listy_odznak(stan, guild=guild)
  msg_id = stan.get("message_id")

  if msg_id:
    try:
      msg = await ch.fetch_message(int(msg_id))
      await msg.edit(
          embed=embed,
          allowed_mentions=discord.AllowedMentions.none(),
      )
      return msg
    except discord.NotFound:
      pass

  nowa_msg = await ch.send(
      embed=embed,
      allowed_mentions=discord.AllowedMentions.none(),
  )
  stan["message_id"] = nowa_msg.id
  zapisz_stan_odznak(stan)
  return nowa_msg


async def dodaj_odznake_do_listy(
    guild: discord.Guild,
    zarzadzajacy: discord.Member,
    numer_czysty: str,
    osoba_czysty: str,
    zrodlo_komendy: str = "nadajodznake",
    wskazany_czlonek: discord.Member | None = None,
) -> tuple[bool, str, str]:
  """
  Dodaje odznakę do stanu, zapisuje plik, odświeża embed na kanale odznak
  i wysyła log komendy. Zwraca: (ok, komunikat_uzytkownika, tekst_rangi).
  """
  stan = wczytaj_stan_odznak()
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
  zapisz_stan_odznak(stan)
  await synchronizuj_embed_odznak(guild, stan)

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


def zbuduj_embed_oczekujacej_zmiany_odznaki(
    tytul_akcji: str,
    blok_zmian: str,
    wywolujacy: discord.Member,
    kolor: discord.Color = KOLOR_LSC_ZLOTO,
) -> discord.Embed:
  """Buduje estetyczny embed oczekujący na potwierdzenie zmiany w grze."""
  opis = (
      "📋 **SZCZEGÓŁY ZMIANY ODZNAKI**\n"
      f"{LINIA_SZEROKA}\n"
      f"```text\n{blok_zmian}\n```\n"
      "⏳ · **Status:** **Oczekuje na wykonanie w grze**\n"
      "👇 · Kliknij **Potwierdź zmianę w grze**, aby zaktualizować listę.\n\n"
      "👑 **ZGŁOSZENIE**\n"
      f"{LINIA_SZEROKA}\n"
      f"🛡️ · **Wystawił:** **{czysta_wartosc_kodu(wywolujacy.display_name)}**"
  )
  embed = discord.Embed(
      title=f"🔧 LSC 🔧 | OsloRP × {tytul_akcji}",
      description=opis,
      color=kolor,
      timestamp=datetime.now(),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × Panel Odznak")
  wymus_max_szerokosc_embeda(embed)
  return embed


def parsuj_liste_odznak_z_rangami(tekst: str) -> tuple[list[dict], list[dict]]:
  """Parsuje tekst z blokami `> <@&ROLE_ID>` oraz wpisami `[nr] - Osoba`."""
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
  """
  Parsuje blok cotygodniowych zmian / awansów, np.:
  - 179 178 175 ... lub -153
  [32] → [52] lub 161 na 100
  +161 Nate Nevada lub + 172 Mao Wang
  Zwraca: (usuniecia, zmiany [(stary, nowy)], dodania [(numer, osoba)])
  """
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
  """Przyciski pod embedem oczekującej zmiany na kanale #odznaki (tylko Zarząd LSC)."""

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

    stan = wczytaj_stan_odznak()
    msg_key = str(interaction.message.id)
    akcja = stan.get("oczekujace", {}).get(msg_key)

    if not akcja:
      await interaction.response.send_message(
          "⚠️ Nie znaleziono danych tej operacji (mogła już zostać zatwierdzona"
          " lub zresetowana).",
          ephemeral=True,
      )
      try:
        await interaction.message.delete()
      except Exception:
        pass
      return

    typ = akcja.get("typ")
    komunikat_wynik = ""

    if typ == "usun":
      numer = str(akcja["numer"])
      sec_key, idx, item = _znajdz_wpis_po_numerze(stan["wpisy"], numer)
      if sec_key is None or idx is None or item is None:
        await interaction.response.send_message(
            f"⚠️ Odznaka `{numer}` nie znajduje się już na liście.",
            ephemeral=True,
        )
        stan["oczekujace"].pop(msg_key, None)
        zapisz_stan_odznak(stan)
        try:
          await interaction.message.delete()
        except Exception:
          pass
        return
      usuniety = stan["wpisy"][sec_key].pop(idx)
      komunikat_wynik = f"- {usuniety['numer']} {usuniety['osoba']}"

    elif typ == "zmien_numer":
      obecny_numer = str(akcja["obecny_numer"])
      nowy_numer = str(akcja["nowy_numer"])

      sec_key, idx, stary_item = _znajdz_wpis_po_numerze(
          stan["wpisy"], obecny_numer
      )
      if sec_key is None or idx is None or stary_item is None:
        await interaction.response.send_message(
            f"⚠️ Nie znaleziono już odznaki `{obecny_numer}` na liście.",
            ephemeral=True,
        )
        return

      if nowy_numer != obecny_numer:
        zajete, _, _ = _znajdz_wpis_po_numerze(stan["wpisy"], nowy_numer)
        if zajete:
          await interaction.response.send_message(
              f"⚠️ Numer `{nowy_numer}` jest już zajęty na liście.",
              ephemeral=True,
          )
          return

      osoba_wpisu = str(stary_item.get("osoba", "")).strip()
      uid_wpisu = stary_item.get("user_id")

      tekst_rangi, role_id_rangi, _ = odczytaj_range_manualnie(
          nowy_numer, interaction.guild
      )
      dopasowany_key, _ = dopasuj_sekcje_po_widelkach(stan, nowy_numer)
      docelowy_key = dopasowany_key or _znajdz_lub_utworz_range(
          stan,
          role_id=role_id_rangi or 0,
          nazwa="" if role_id_rangi else tekst_rangi,
      )

      stan["wpisy"][sec_key].pop(idx)
      stan["wpisy"].setdefault(docelowy_key, []).append({
          "numer": nowy_numer,
          "osoba": osoba_wpisu,
          "user_id": uid_wpisu,
      })
      komunikat_wynik = f"[{obecny_numer}] → [{nowy_numer}] {osoba_wpisu}"

    elif typ == "zmien_dane":
      numer = str(akcja["numer"])
      nowa_osoba = str(akcja["nowa_osoba"])

      sec_key, idx, stary_item = _znajdz_wpis_po_numerze(stan["wpisy"], numer)
      if sec_key is None or idx is None or stary_item is None:
        await interaction.response.send_message(
            f"⚠️ Nie znaleziono już odznaki `{numer}` na liście.",
            ephemeral=True,
        )
        return

      dopasowany = znajdz_osobe_na_dc(interaction.guild, nowa_osoba)
      stary_item["osoba"] = nowa_osoba
      stary_item["user_id"] = dopasowany.id if dopasowany else None
      komunikat_wynik = f"[{numer}] - {nowa_osoba}"

    elif typ == "awanse_grupowe":
      usuniecia_lista: list[str] = [str(x) for x in akcja.get("usuniecia", [])]
      zmiany_lista: list[list[str]] = akcja.get("zmiany", [])
      dodania_lista: list[list[str]] = akcja.get("dodania", [])

      usunieto_ok = 0
      zmieniono_ok = 0
      dodano_ok = 0
      uwagi: list[str] = []

      for nr_usun in usuniecia_lista:
        sec_key, idx, item = _znajdz_wpis_po_numerze(stan["wpisy"], nr_usun)
        if sec_key is not None and idx is not None and item is not None:
          stan["wpisy"][sec_key].pop(idx)
          usunieto_ok += 1
        else:
          uwagi.append(f"brak #{nr_usun} do usunięcia")

      for para in zmiany_lista:
        if len(para) < 2:
          continue
        stary_nr, nowy_nr = str(para[0]).strip(), str(para[1]).strip()

        sec_key, idx, item = _znajdz_wpis_po_numerze(stan["wpisy"], stary_nr)
        if sec_key is None or idx is None or item is not None:
          pass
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

        if nowy_nr != stary_nr:
          tekst_rangi, role_id_rangi, _ = odczytaj_range_manualnie(
              nowy_nr, interaction.guild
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

        dopasowany_dc = znajdz_osobe_na_dc(interaction.guild, osoba_dodaj)
        stan["wpisy"].setdefault(sek_widelki, []).append({
            "numer": nr_dodaj,
            "osoba": osoba_dodaj,
            "user_id": dopasowany_dc.id if dopasowany_dc else None,
        })
        dodano_ok += 1

      komunikat_wynik = (
          f"usunięto: {usunieto_ok}, zmieniono: {zmieniono_ok},"
          f" dodano: {dodano_ok}"
          + (f" ({', '.join(uwagi[:5])})" if uwagi else "")
      )

    stan["oczekujace"].pop(msg_key, None)
    zapisz_stan_odznak(stan)
    await synchronizuj_embed_odznak(interaction.guild, stan)

    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "odznaka_potwierdzona_w_grze",
        f"Zaktualizowano embed odznak po zmianie w grze: `{komunikat_wynik}`",
    )

    await interaction.response.send_message(
        f"✅ Zaktualizowano embed odznak (`{komunikat_wynik}`) i usunięto"
        " powiadomienie z kanału.",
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
    if not interaction.message:
      return

    stan = wczytaj_stan_odznak()
    stan.get("oczekujace", {}).pop(str(interaction.message.id), None)
    zapisz_stan_odznak(stan)

    await interaction.response.send_message(
        "🗑️ Anulowano oczekującą zmianę i usunięto wiadomość.",
        ephemeral=True,
        allowed_mentions=discord.AllowedMentions.none(),
    )
    try:
      await interaction.message.delete()
    except (discord.NotFound, discord.Forbidden):
      pass


async def wyslij_oczekujaca_zmiane_odznaki(
    guild: discord.Guild,
    stan: dict,
    tytul_akcji: str,
    blok_zmian: str,
    wywolujacy: discord.Member,
    akcja_payload: dict,
    kolor: discord.Color = KOLOR_LSC_ZLOTO,
) -> bool:
  channel_id = stan.get("channel_id") or KANAL_ODZNAKI_ID
  ch = guild.get_channel(channel_id)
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
  zapisz_stan_odznak(stan)
  return True


# ==============================================================================
# 7. URUCHAMIANIE BOTA I REJESTRACJA PERSISTENT VIEWS
# ==============================================================================
@bot.event
async def on_ready():
  bot.add_view(PanelTworzeniaTicketowView())
  bot.add_view(PanelAkcjiTicketuView())
  bot.add_view(PanelRaportuTicketuView())
  bot.add_view(CofnijMinusView())
  bot.add_view(PotwierdzPlusInzView())
  bot.add_view(PotwierdzZmianeOdznakiView())

  print(f"Zalogowano jako {bot.user} (LSC Kadra, Tickety & Odznaki)")
  try:
    for guild in bot.guilds:
      bot.tree.clear_commands(guild=guild)
      await bot.tree.sync(guild=guild)

    synced = await bot.tree.sync()
    print(f"Zsynchronizowano {len(synced)} komend ukośnika.")
  except Exception as e:
    print(f"Błąd synchronizacji komend: {e}")


# ==============================================================================
# 8. KOMENDY: PLUSY, MINUSY, POCHWAŁY + TICKETY + ODZNAKI
# ==============================================================================
@bot.tree.command(
    name="plus",
    description="[Kadra LSC] Nadaj +1 plusa (dla Inż. wymaga zatwierdzenia Zarządu)",
)
@app_commands.describe(
    osoba="Pracownik, któremu nadajesz plusa",
    powod="Powód przyznania plusa",
)
async def plus_cmd(
    interaction: discord.Interaction, osoba: discord.Member, powod: str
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
          f"⚠️ Nie wysłano wniosku dla {osoba_info}: **Limit 20/20 plusów osiągnięty** (`20/20`).",
          ephemeral=True,
      )
      return

    opis = (
        "👤 **INFORMACJE O PRACOWNIKU**\n"
        f"{LINIA_SZEROKA}\n"
        f"🪪 · **Pracownik:** {osoba_info}\n"
        "➕ · **Wnioskowane Plusy:** `1`\n"
        f"⭐ · **Aktualny Stan Plusów:** `{obecny_stan}/20` → `{obecny_stan + 1}/20`\n"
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
        timestamp=datetime.now(),
    )
    embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

    await wyslij_do_kanalu_pmp(
        interaction.guild,
        embed=embed,
        ghost_ping_content=ghost_ping,
        view=PotwierdzPlusInzView([osoba.id]),
    )
    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "plus (oczekuje na Zarząd)",
        f"Osoba: {osoba_info} | Aktualny stan: `{obecny_stan}/20` | Powód: `{powod_czysty}`",
    )
    await interaction.response.send_message(
        f"⏳ Wysłano propozycję +1 plusa dla {osoba_info} — **czeka na potwierdzenie Zarządu**.",
        ephemeral=True,
    )
    return

  ok, stan, status = await nadaj_kolejny_plus_pracownikowi(
      interaction.guild, osoba, interaction.user
  )

  if not ok:
    await interaction.response.send_message(
        f"⚠️ Nie przyznano plusa dla {osoba_info}: **{status}** (`{stan}/20`).",
        ephemeral=True,
    )
    return

  opis = (
      "👤 **INFORMACJE O PRACOWNIKU**\n"
      f"{LINIA_SZEROKA}\n"
      f"🪪 · **Pracownik:** {osoba_info}\n"
      "➕ · **Nadano Plusów:** `1`\n"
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
      timestamp=datetime.now(),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await wyslij_do_kanalu_pmp(
      interaction.guild, embed=embed, ghost_ping_content=ghost_ping
  )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "plus",
      f"Osoba: {osoba_info} | Stan: `{stan}/20` | Powód: `{powod_czysty}`",
  )
  await interaction.response.send_message(
      f"✅ Przyznano +1 plusa dla {osoba_info} (`{stan}/20`).",
      ephemeral=True,
  )


@bot.tree.command(
    name="plusy",
    description="[Kadra LSC] Nadaj +1 plusa wielu osobom naraz (dla Inż. wymaga Zarządu)",
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób, np. @osoba1 @osoba2 @osoba3",
    powod="Wspólny powód przyznania plusów",
)
async def plusy_cmd(
    interaction: discord.Interaction, osoby: str, powod: str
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
        kandydaci_members.append(m)
        kandydaci_id.append(m.id)
        kandydaci.append(
            f"⭐ · {format_ping_i_nick(m)} — stan: `{obecny_stan}/20` →"
            f" `{obecny_stan + 1}/20`"
        )

    if not kandydaci:
      await interaction.response.send_message(
          "⚠️ Nikomu nie wysłano wniosku o plusa:\n" + "\n".join(pominieti),
          ephemeral=True,
      )
      return

    opis = (
        "👥 **INFORMACJE O PRACOWNIKACH**\n"
        f"{LINIA_SZEROKA}\n"
        "➕ · **Wnioskowane Plusy:** `1` / osoba\n"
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
        timestamp=datetime.now(),
    )
    embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

    await wyslij_do_kanalu_pmp(
        interaction.guild,
        embed=embed,
        ghost_ping_content=zbuduj_pingi_pracownikow(kandydaci_members),
        view=PotwierdzPlusInzView(kandydaci_id),
    )
    await wyslij_log_komendy(
        interaction.guild,
        interaction.user,
        "plusy (oczekuje na Zarząd)",
        f"Wniosek dla {len(kandydaci)} os. | Powód: `{powod_czysty}`",
    )

    info_dod = (
        "\n⚠️ Pominięto:\n" + "\n".join(pominieti) if pominieti else ""
    )
    await interaction.response.send_message(
        f"⏳ Wysłano wniosek o plusy dla **{len(kandydaci)}** osób — **czeka na potwierdzenie Zarządu**.{info_dod}",
        ephemeral=True,
    )
    return

  przyznani: list[str] = []
  przyznani_members: list[discord.Member] = []
  pominieti_zarzad: list[str] = []

  for m in members:
    ok, stan, status = await nadaj_kolejny_plus_pracownikowi(
        interaction.guild, m, interaction.user
    )
    if ok:
      przyznani_members.append(m)
      przyznani.append(f"⭐ · {format_ping_i_nick(m)} — stan: `{stan}/20`")
    else:
      pominieti_zarzad.append(
          f"• {format_ping_i_nick(m)} ({status} — `{stan}/20`)"
      )

  if not przyznani:
    await interaction.response.send_message(
        "⚠️ Nikomu nie przyznano plusa:\n" + "\n".join(pominieti_zarzad),
        ephemeral=True,
    )
    return

  opis = (
      "👥 **INFORMACJE O PRACOWNIKACH**\n"
      f"{LINIA_SZEROKA}\n"
      "➕ · **Nadano Plusów:** `1` / osoba\n"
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
      timestamp=datetime.now(),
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
      f"Przyznano dla {len(przyznani)} os. | Powód: `{powod_czysty}`",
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
    description="[Kadra LSC] Nadaj kolejny próg minusa (-1/3, -2/3, -3/3)",
)
@app_commands.describe(
    osoba="Pracownik, któremu nadajesz minusa",
    powod="Powód przyznania minusa",
)
async def minus_cmd(
    interaction: discord.Interaction, osoba: discord.Member, powod: str
):
  if not czy_kadra_pmp(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień do nadawania minusów.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  ok, poziom, etykieta, status = await nadaj_kolejny_minus_pracownikowi(
      interaction.guild, osoba, interaction.user
  )
  powod_czysty = czysta_wartosc_kodu(powod)
  osoba_info = format_ping_i_nick(osoba)
  nadajacy_ping = format_tylko_ping(interaction.user)

  if not ok:
    await interaction.response.send_message(
        f"⚠️ Nie przyznano minusa dla {osoba_info}: **{status}**.",
        ephemeral=True,
    )
    return

  uwaga_degrad = (
      "\n🚨 · **UWAGA:** Pracownik osiągnął **`-3/3`** minusów — **wymagana"
      " degradacja**!"
      if poziom == 3
      else ""
  )
  opis = (
      "👤 **INFORMACJE O PRACOWNIKU**\n"
      f"{LINIA_SZEROKA}\n"
      f"🪪 · **Pracownik:** {osoba_info}\n"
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
      timestamp=datetime.now(),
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
      f"Osoba: {osoba_info} | Próg: `{etykieta}` | Powód: `{powod_czysty}`",
  )
  await interaction.response.send_message(
      f"✅ Nadano próg `{etykieta}` dla {osoba_info}.", ephemeral=True
  )


@bot.tree.command(
    name="minusy",
    description="[Kadra LSC] Nadaj kolejny próg minusa wielu osobom naraz",
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób, np. @osoba1 @osoba2 @osoba3",
    powod="Wspólny powód przyznania minusów",
)
async def minusy_cmd(
    interaction: discord.Interaction, osoby: str, powod: str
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
    ok, poziom, etykieta, status = await nadaj_kolejny_minus_pracownikowi(
        interaction.guild, m, interaction.user
    )
    if ok:
      przyznani_members.append(m)
      przyznane_id.append(m.id)
      dopisek_3 = " — **DEGRAD (`-3/3`)!**" if poziom == 3 else ""
      if poziom == 3:
        ma_trzy_minusy = True
      przyznani.append(
          f"🔻 · {format_ping_i_nick(m)} — próg: `{etykieta}`{dopisek_3}"
      )
    else:
      pominieti.append(f"• {format_ping_i_nick(m)} ({status})")

  if not przyznani:
    await interaction.response.send_message(
        "⚠️ Nikomu nie przyznano minusa:\n" + "\n".join(pominieti),
        ephemeral=True,
    )
    return

  uwaga_degrad = (
      "\n🚨 · **UWAGA:** Wśród oznaczonych są osoby z **`-3/3`** minusów —"
      " **należy nadać degradację**!"
      if ma_trzy_minusy
      else ""
  )
  opis = (
      "👥 **INFORMACJE O PRACOWNIKACH**\n"
      f"{LINIA_SZEROKA}\n"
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
      timestamp=datetime.now(),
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
      f"Przyznano dla {len(przyznani)} os. | Powód: `{powod_czysty}`",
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
    description="[Kadra LSC] Nadaj pochwałę (1/2 lub 2/2; przy 2/2 przyznaje +1 plusa)",
)
@app_commands.describe(
    osoba="Pracownik, któremu nadajesz pochwałę",
    powod="Powód przyznania pochwały",
)
async def pochwala_cmd(
    interaction: discord.Interaction, osoba: discord.Member, powod: str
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
      dodano_plusa,
      stan_plusow,
      info_plusa,
  ) = await nadaj_kolejna_pochwale_pracownikowi(
      interaction.guild, osoba, interaction.user
  )
  powod_czysty = czysta_wartosc_kodu(powod)
  osoba_info = format_ping_i_nick(osoba)
  nadajacy_ping = format_tylko_ping(interaction.user)

  if not ok:
    await interaction.response.send_message(
        f"⚠️ Nie przyznano pochwały dla {osoba_info}: **{info_plusa}**.",
        ephemeral=True,
    )
    return

  info_2_na_2 = ""
  if poziom == 2:
    if dodano_plusa:
      info_2_na_2 = (
          "\n⭐ · **POCHWAŁA 2/2:** Osiągnięto pełne `2/2` pochwał —"
          f" **przyznano +1 plusa** (aktualnie `{stan_plusow}/20`)!"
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
      f"🏅 · **Poziom Pochwały:** `{etykieta}`\n"
      f"📝 · **Powód Nadania:** **{powod_czysty}**{info_2_na_2}\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      f"{LINIA_SZEROKA}\n"
      f"👑 · **Przyznał:** {nadajacy_ping}"
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × POCHWAŁY",
      description=opis,
      color=KOLOR_LSC_NIEBIESKI,
      timestamp=datetime.now(),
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
          f"Osoba: {osoba_info} | Pochwała: `{etykieta}` | Plus:"
          f" `{dodano_plusa}` | Powód: `{powod_czysty}`"
      ),
  )
  await interaction.response.send_message(
      f"✅ Nadano pochwałę `{etykieta}` dla {osoba_info}.", ephemeral=True
  )


@bot.tree.command(
    name="pochwaly",
    description="[Kadra LSC] Nadaj pochwałę wielu osobom naraz (1/2 lub 2/2)",
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób, np. @osoba1 @osoba2 @osoba3",
    powod="Wspólny powód przyznania pochwał",
)
async def pochwaly_cmd(
    interaction: discord.Interaction, osoby: str, powod: str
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
        dodano_plusa,
        stan_plusow,
        info_plusa,
    ) = await nadaj_kolejna_pochwale_pracownikowi(
        interaction.guild, m, interaction.user
    )
    if ok:
      przyznani_members.append(m)
      dopisek_plus = ""
      if poziom == 2:
        if dodano_plusa:
          byl_plus_z_pochwaly = True
          dopisek_plus = f" — **+1 PLUS (`{stan_plusow}/20`)!**"
        else:
          dopisek_plus = f" (*plus: {info_plusa}*)"
      przyznani.append(
          f"🏅 · {format_ping_i_nick(m)} — pochwała: `{etykieta}`{dopisek_plus}"
      )
    else:
      pominieti.append(f"• {format_ping_i_nick(m)} ({info_plusa})")

  if not przyznani:
    await interaction.response.send_message(
        "⚠️ Nikomu nie przyznano pochwały:\n" + "\n".join(pominieti),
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
      timestamp=datetime.now(),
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
      f"Przyznano dla {len(przyznani)} os. | Powód: `{powod_czysty}`",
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
  )
  await interaction.response.send_message(
      komunikat,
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

  stan = wczytaj_stan_odznak()
  sec_key, _, item = _znajdz_wpis_po_numerze(stan["wpisy"], numer_czysty)
  if sec_key is None or item is None:
    await interaction.response.send_message(
        f"❌ Nie znaleziono odznaki `{numer_czysty}` na liście.",
        ephemeral=True,
    )
    return

  log_linia = f"- {item['numer']} {item['osoba']}"
  wyslano = await wyslij_oczekujaca_zmiane_odznaki(
      interaction.guild,
      stan,
      tytul_akcji="USUNIĘCIE ODZNAKI",
      blok_zmian=log_linia,
      wywolujacy=interaction.user,
      akcja_payload={
          "typ": "usun",
          "numer": str(item["numer"]),
          "osoba": str(item["osoba"]),
          "log_linia": log_linia,
      },
      kolor=KOLOR_LSC_CZERWONY,
  )
  if not wyslano:
    await interaction.response.send_message(
        f"❌ Nie znaleziono kanału odznak o ID `{KANAL_ODZNAKI_ID}`.",
        ephemeral=True,
    )
    return

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "odznakausun (oczekuje)",
      f"`{log_linia}`",
  )
  await interaction.response.send_message(
      f"⏳ Wysłano `{log_linia}` na kanał odznak — kliknij **Potwierdź zmianę"
      " w grze**, aby usunąć wpis z listy.",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="odznaka",
    description="[Zarząd] Przenieś osobę z odznaki [XX] na odznakę [XX]",
)
@app_commands.describe(
    obecny_numer="Obecny numer odznaki [XX], np. 180 lub [180]",
    nowy_numer="Docelowy numer odznaki [XX], np. 184 lub [184]",
)
async def odznaka_cmd(
    interaction: discord.Interaction,
    obecny_numer: str,
    nowy_numer: str,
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

  stary_czysty = obecny_numer.strip().strip("[]")
  nowy_czysty = nowy_numer.strip().strip("[]")
  if not stary_czysty or not nowy_czysty:
    await interaction.response.send_message(
        "❌ Podaj poprawny `obecny_numer` oraz `nowy_numer` (np. `180` na"
        " `184`).",
        ephemeral=True,
    )
    return

  stan = wczytaj_stan_odznak()
  sec_key, _, item = _znajdz_wpis_po_numerze(stan["wpisy"], stary_czysty)
  if sec_key is None or item is None:
    await interaction.response.send_message(
        f"❌ Nie znaleziono odznaki `[{stary_czysty}]` na liście.",
        ephemeral=True,
    )
    return

  if nowy_czysty != stary_czysty:
    zajete_sec, _, _ = _znajdz_wpis_po_numerze(stan["wpisy"], nowy_czysty)
    if zajete_sec:
      await interaction.response.send_message(
          f"⚠️ Numer `[{nowy_czysty}]` jest już zajęty na liście.",
          ephemeral=True,
      )
      return

  osoba_wpisu = str(item["osoba"])
  log_linia = f"[{stary_czysty}] → [{nowy_czysty}] {osoba_wpisu}"
  wyslano = await wyslij_oczekujaca_zmiane_odznaki(
      interaction.guild,
      stan,
      tytul_akcji="ZMIANA NUMERU ODZNAKI",
      blok_zmian=log_linia,
      wywolujacy=interaction.user,
      akcja_payload={
          "typ": "zmien_numer",
          "obecny_numer": stary_czysty,
          "nowy_numer": nowy_czysty,
          "log_linia": log_linia,
      },
      kolor=KOLOR_LSC_NIEBIESKI,
  )
  if not wyslano:
    await interaction.response.send_message(
        f"❌ Nie znaleziono kanału odznak o ID `{KANAL_ODZNAKI_ID}`.",
        ephemeral=True,
    )
    return

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "odznaka (oczekuje)",
      f"`{log_linia}`",
  )
  await interaction.response.send_message(
      f"⏳ Wysłano `{log_linia}` na kanał odznak — kliknij **Potwierdź zmianę"
      " w grze**, aby przenieść osobę.",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="zmiendane",
    description="[Zarząd] Ustaw nowe dane / osobę przy wybranej odznace, np. 184 James Carter",
)
@app_commands.describe(
    odznaka="Numer odznaki, np. 184",
    nowa_osoba="Nowe imię i nazwisko przypisane do odznaki, np. James Carter",
)
async def zmien_dane_cmd(
    interaction: discord.Interaction,
    odznaka: str,
    nowa_osoba: str,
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

  numer_czysty = odznaka.strip()
  osoba_czysty = nowa_osoba.strip()
  if not numer_czysty or not osoba_czysty:
    await interaction.response.send_message(
        "❌ Podaj poprawny numer odznaki oraz nowe imię i nazwisko.",
        ephemeral=True,
    )
    return

  stan = wczytaj_stan_odznak()
  sec_key, _, item = _znajdz_wpis_po_numerze(stan["wpisy"], numer_czysty)
  if sec_key is None or item is None:
    await interaction.response.send_message(
        f"❌ Nie znaleziono odznaki `{numer_czysty}` na liście.",
        ephemeral=True,
    )
    return

  log_linia = f"[{numer_czysty}] {item['osoba']} → {osoba_czysty}"
  wyslano = await wyslij_oczekujaca_zmiane_odznaki(
      interaction.guild,
      stan,
      tytul_akcji="ZMIANA DANYCH PRZY ODZNACE",
      blok_zmian=log_linia,
      wywolujacy=interaction.user,
      akcja_payload={
          "typ": "zmien_dane",
          "numer": numer_czysty,
          "nowa_osoba": osoba_czysty,
          "log_linia": log_linia,
      },
      kolor=KOLOR_LSC_NIEBIESKI,
  )
  if not wyslano:
    await interaction.response.send_message(
        f"❌ Nie znaleziono kanału odznak o ID `{KANAL_ODZNAKI_ID}`.",
        ephemeral=True,
    )
    return

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "zmiendane (oczekuje)",
      f"`{log_linia}`",
  )
  await interaction.response.send_message(
      f"⏳ Wysłano `{log_linia}` na kanał odznak — kliknij **Potwierdź zmianę"
      " w grze**, aby zaktualizować dane osoby.",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="odznakiall",
    description="[Zarząd] Grupowy import cotygodniowych awansów, usunięć i dodań odznak",
)
@app_commands.describe(
    zmiany="Wklej blok zmian, np. '-153', '161 na 100', '[32] → [52]', '+161 Nate Nevada'",
)
async def odznakiall_cmd(interaction: discord.Interaction, zmiany: str):
  if not czy_zarzad(interaction.user) or not isinstance(
      interaction.user, discord.Member
  ):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może zarządzać odznakami.", ephemeral=True
    )
    return
  if not interaction.guild:
    return

  usuniecia, lista_zmian, lista_dodan = parsuj_grupowe_awanse_i_usuniecia(
      zmiany
  )
  if not usuniecia and not lista_zmian and not lista_dodan:
    await interaction.response.send_message(
        "❌ Nie wykryto żadnych zmian w formacie `-153`, `161 na 100`,"
        " `[32] → [52]` ani `+161 Osoba`.",
        ephemeral=True,
    )
    return

  stan = wczytaj_stan_odznak()
  podglad_tekstu = _format_podgladu_grupowych_zmian(
      usuniecia, lista_zmian, lista_dodan
  )

  wyslano = await wyslij_oczekujaca_zmiane_odznaki(
      interaction.guild,
      stan,
      tytul_akcji="AWANSE I ZMIANY GRUPOWE ODZNAK",
      blok_zmian=podglad_tekstu,
      wywolujacy=interaction.user,
      akcja_payload={
          "typ": "awanse_grupowe",
          "usuniecia": usuniecia,
          "zmiany": [[a, b] for a, b in lista_zmian],
          "dodania": [[nr, os_] for nr, os_ in lista_dodan],
      },
      kolor=KOLOR_LSC_ZLOTO,
  )
  if not wyslano:
    await interaction.response.send_message(
        f"❌ Nie znaleziono kanału odznak o ID `{KANAL_ODZNAKI_ID}`.",
        ephemeral=True,
    )
    return

  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "odznakiall (oczekuje)",
      (
          f"Usunięć: `{len(usuniecia)}` | Zmian: `{len(lista_zmian)}` |"
          f" Dodań: `{len(lista_dodan)}`"
      ),
  )
  await interaction.response.send_message(
      f"⏳ Wysłano blok **{len(usuniecia)}** usunięć,"
      f" **{len(lista_zmian)}** zmian i **{len(lista_dodan)}** dodań na"
      " kanał odznak — kliknij **Potwierdź zmianę w grze**, aby"
      " zaktualizować listę.",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


@bot.tree.command(
    name="odznaka_import_pelny",
    description="[Zarząd] Importuj całą listę z automatycznym przypisaniem ról bez zakresów",
)
@app_commands.describe(
    lista="Wklej całą listę z wpisami [numer] - Osoba",
    nadpisz="Czy wyczyścić poprzednią listę przed importem (domyślnie: True)",
)
async def odznaka_import_pelny_cmd(
    interaction: discord.Interaction,
    lista: str,
    nadpisz: bool = True,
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

  sekcje_parsowane, wpisy_parsowane = parsuj_liste_odznak_z_rangami(lista)
  if not wpisy_parsowane:
    await interaction.response.send_message(
        "❌ Nie wykryto żadnych wpisów w formacie `[numer] - Imię Nazwisko`.",
        ephemeral=True,
    )
    return

  stan = _domyslny_stan_odznak() if nadpisz else wczytaj_stan_odznak()
  stan["channel_id"] = KANAL_ODZNAKI_ID

  for sek in sekcje_parsowane:
    _znajdz_lub_utworz_range(
        stan,
        role_id=int(sek["role_id"]),
        nazwa=str(sek.get("nazwa", "")),
    )

  dodane = 0
  dopasowani_dc = 0
  pominiete_duplikaty = 0

  for wpis in wpisy_parsowane:
    numer = wpis["numer"]
    osoba = wpis["osoba"]
    key = wpis["key"]

    istniejace, _, _ = _znajdz_wpis_po_numerze(stan["wpisy"], numer)
    if istniejace:
      pominiete_duplikaty += 1
      continue

    dopasowany_widelkami, _ = dopasuj_sekcje_po_widelkach(stan, numer)
    docelowy_key = dopasowany_widelkami or key

    stan["wpisy"].setdefault(docelowy_key, [])
    member = znajdz_osobe_na_dc(interaction.guild, osoba)
    if member:
      dopasowani_dc += 1

    stan["wpisy"][docelowy_key].append({
        "numer": numer,
        "osoba": osoba,
        "user_id": member.id if member else None,
    })
    dodane += 1

  zapisz_stan_odznak(stan)
  await synchronizuj_embed_odznak(interaction.guild, stan)
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "odznaka_import_pelny",
      (
          f"Zaimportowano `{dodane}` odznak z przypisaniem ról"
          f" (dopasowano na DC: `{dopasowani_dc}`)."
      ),
  )

  info_dup = (
      f"\n⚠️ Pominięto duplikaty numerów: **{pominiete_duplikaty}**"
      if pominiete_duplikaty
      else ""
  )
  await interaction.response.send_message(
      f"✅ Zaimportowano **{dodane}** odznak (dopasowano na DC:"
      f" **{dopasowani_dc}**).{info_dup}",
      ephemeral=True,
      allowed_mentions=discord.AllowedMentions.none(),
  )


# --- KOMENDY TICKET TOOL (TYLKO ZARZĄD LSC) ---
@bot.tree.command(
    name="ticket_panel",
    description="[Zarząd] Wyślij panel otwierania ticketów LSC",
)
async def ticket_panel_cmd(interaction: discord.Interaction):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może wysłać panel ticketów.", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, (discord.TextChannel, discord.Thread)):
    await interaction.response.send_message(
        "❌ Komenda działa na kanale tekstowym lub w wątku.", ephemeral=True
    )
    return

  embed = zbuduj_embed_panelu_ticketow(interaction.guild)
  await interaction.channel.send(embed=embed, view=PanelTworzeniaTicketowView())
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "ticket_panel",
      f"Wysłano panel ticketów na {interaction.channel.mention}",
  )
  await interaction.response.send_message(
      "✅ Wysłano panel ticketów.", ephemeral=True
  )


@bot.tree.command(
    name="add", description="[Zarząd] Dodaj użytkownika do obecnego ticketu"
)
@app_commands.describe(osoba="Użytkownik do dodania")
async def ticket_add_cmd(
    interaction: discord.Interaction, osoba: discord.Member
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień!", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, (discord.TextChannel, discord.Thread)):
    return
  if isinstance(interaction.channel, discord.Thread):
    await interaction.channel.add_user(osoba)
  else:
    await interaction.channel.set_permissions(
        osoba,
        view_channel=True,
        send_messages=True,
        read_message_history=True,
        attach_files=True,
    )
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "add",
      f"Dodano {osoba.mention} do {interaction.channel.mention}",
  )
  await interaction.response.send_message(
      f"✅ Dodano {osoba.mention} do ticketu.", ephemeral=True
  )


@bot.tree.command(
    name="remove", description="[Zarząd] Usuń użytkownika z obecnego ticketu"
)
@app_commands.describe(osoba="Użytkownik do usunięcia")
async def ticket_remove_cmd(
    interaction: discord.Interaction, osoba: discord.Member
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień!", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, (discord.TextChannel, discord.Thread)):
    return
  if isinstance(interaction.channel, discord.Thread):
    await interaction.channel.remove_user(osoba)
  else:
    await interaction.channel.set_permissions(osoba, overwrite=None)
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "remove",
      f"Usunięto {osoba.mention} z {interaction.channel.mention}",
  )
  await interaction.response.send_message(
      f"🔒 Usunięto {osoba.mention} z ticketu.", ephemeral=True
  )


@bot.tree.command(
    name="rename", description="[Zarząd] Zmień nazwę obecnego ticketu"
)
@app_commands.describe(nazwa="Nowa nazwa ticketu")
async def ticket_rename_cmd(interaction: discord.Interaction, nazwa: str):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień!", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, (discord.TextChannel, discord.Thread)):
    return
  czysta = normalizuj_nazwe_ticketu(nazwa)
  if not czysta:
    await interaction.response.send_message(
        "❌ Podaj poprawną nazwę.", ephemeral=True
    )
    return
  await interaction.channel.edit(name=czysta)
  await wyslij_log_komendy(
      interaction.guild,
      interaction.user,
      "rename",
      f"Zmieniono nazwę kanału na `{czysta}`",
  )
  await interaction.response.send_message(
      f"✅ Zmieniono nazwę ticketu na **`{czysta}`**.", ephemeral=True
  )


@bot.tree.command(
    name="close", description="[Zarząd] Zamknij i usuń obecny ticket"
)
async def ticket_close_cmd(interaction: discord.Interaction):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień!", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, (discord.TextChannel, discord.Thread)):
    return
  await interaction.response.send_message(
      "⚠️ **Pierwsze potwierdzenie (1/2):** Czy chcesz zamknąć ten ticket?",
      view=PierwszePotwierdzenieZamknieciaView(),
      ephemeral=True,
  )


# ==============================================================================
# 9. URUCHOMIENIE
# ==============================================================================
keep_alive()

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
  print(
      "❌ Błąd krytyczny: Nie znaleziono zmiennej środowiskowej DISCORD_TOKEN!"
  )
else:
  bot.run(TOKEN)
