"""Where in the world to look, and in which language.

What the live tests showed (10 Dec 2026): switching the Google or Bing *edition* (UK, India, Australia ...) barely changes
English results. What does widen coverage is (1) putting the place into the query, so local outlets surface,
(2) searching in the local language, and (3) asking for named trade and business publishers directly.
So a region here is a set of place words; a language is a translated set of event words.

Facts stay checked the same way. Only English pages can be read by the fact checker, so a native-language hit never
becomes a scored row: it goes to the "Worldwide leads" sheet, unverified, with a translate link, for a person to read."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Region:
    id: str
    label: str
    places: tuple[str, ...]           # English place words OR'd into the query
    google: tuple[str, str, str]      # hl, gl, ceid
    bing: str                         # market


REGIONS: dict[str, Region] = {r.id: r for r in [
    Region("us", "United States", (), ("en-US", "US", "US:en"), "en-US"),
    Region("canada", "Canada", ("Canada", "Toronto", "Vancouver"), ("en-CA", "CA", "CA:en"), "en-CA"),
    Region("uk_ie", "United Kingdom and Ireland", ("UK", "Britain", "London", "Ireland", "Dublin"), ("en-GB", "GB", "GB:en"), "en-GB"),
    Region("europe", "Europe", ("Germany", "France", "Switzerland", "Netherlands", "Sweden", "Denmark", "Italy", "Spain", "Belgium"),
           ("en-GB", "GB", "GB:en"), "en-GB"),
    Region("india", "India", ("India", "Mumbai", "Bengaluru", "Hyderabad", "New Delhi"), ("en-IN", "IN", "IN:en"), "en-IN"),
    Region("apac", "Asia Pacific", ("Singapore", "Australia", "New Zealand", "Hong Kong", "Malaysia", "Philippines", "Indonesia"),
           ("en-SG", "SG", "SG:en"), "en-SG"),
    Region("east_asia", "Japan, Korea, China, Taiwan", ("Japan", "Tokyo", "Korea", "Seoul", "China", "Shanghai", "Taiwan"),
           ("en-US", "US", "US:en"), "en-US"),
    Region("middle_east", "Middle East", ("UAE", "Dubai", "Saudi Arabia", "Israel", "Qatar"), ("en-US", "US", "US:en"), "en-US"),
    Region("africa", "Africa", ("South Africa", "Nigeria", "Kenya", "Egypt"), ("en-ZA", "ZA", "ZA:en"), "en-ZA"),
    Region("latam", "Latin America", ("Brazil", "Mexico", "Argentina", "Chile", "Colombia"), ("en-US", "US", "US:en"), "en-US"),
]}

# search areas the user can choose
SCOPES = {
    "us": ["us"],                                                   # the default for quick runs (and on Vercel)
    "english": ["us", "canada", "uk_ie", "india", "apac", "middle_east", "africa", "europe", "east_asia", "latam"],
    "world": ["us", "canada", "uk_ie", "india", "apac", "middle_east", "africa", "europe", "east_asia", "latam"],  # + local languages
}


@dataclass(frozen=True)
class Language:
    code: str
    label: str
    google: tuple[str, str, str]
    bing: str
    region: str                       # region id used to tag the hit
    events: dict[str, str]            # angle -> translated OR-group of event words


LANGUAGES: dict[str, Language] = {l.code: l for l in [
    Language("de", "German", ("de", "DE", "DE:de"), "de-DE", "europe", {
        "name promised, not given": '"neuer Name" OR "neuen Namen" OR Umbenennung OR "neue Marke"',
        "deal": '"Übernahme abgeschlossen" OR Fusion OR "übernimmt"',
        "carve-out or spin-off": 'Ausgliederung OR Abspaltung OR Börsengang',
        "joint venture": '"Joint Venture" OR Gemeinschaftsunternehmen',
        "rebrand": 'Umbenennung OR Rebranding OR "neues Markenbild"'}),
    Language("fr", "French", ("fr", "FR", "FR:fr"), "fr-FR", "europe", {
        "name promised, not given": '"nouveau nom" OR "changement de nom" OR "nouvelle marque"',
        "deal": '"finalise l\'acquisition" OR fusion OR "rachète"',
        "carve-out or spin-off": 'scission OR "filiale indépendante" OR introduction',
        "joint venture": 'coentreprise OR "joint-venture"',
        "rebrand": 'rebranding OR "nouvelle identité" OR "change de nom"'}),
    Language("es", "Spanish", ("es-419", "MX", "MX:es-419"), "es-ES", "latam", {
        "name promised, not given": '"nuevo nombre" OR "cambio de nombre" OR "nueva marca"',
        "deal": '"completa la adquisición" OR fusión OR adquiere',
        "carve-out or spin-off": 'escisión OR "empresa independiente"',
        "joint venture": '"empresa conjunta" OR "joint venture"',
        "rebrand": 'rebranding OR "nueva identidad" OR "cambia de nombre"'}),
    Language("pt", "Portuguese", ("pt-BR", "BR", "BR:pt-419"), "pt-BR", "latam", {
        "name promised, not given": '"novo nome" OR "mudança de nome" OR "nova marca"',
        "deal": '"conclui a aquisição" OR fusão OR adquire',
        "carve-out or spin-off": 'cisão OR "empresa independente"',
        "joint venture": '"joint venture" OR "empresa conjunta"',
        "rebrand": 'rebranding OR "nova identidade" OR "muda de nome"'}),
    Language("it", "Italian", ("it", "IT", "IT:it"), "it-IT", "europe", {
        "name promised, not given": '"nuovo nome" OR "cambio di nome" OR "nuovo marchio"',
        "deal": '"completa l\'acquisizione" OR fusione OR acquisisce',
        "carve-out or spin-off": 'scorporo OR "società indipendente"',
        "joint venture": '"joint venture" OR "società comune"',
        "rebrand": 'rebranding OR "nuova identità" OR "cambia nome"'}),
    Language("ja", "Japanese", ("ja", "JP", "JP:ja"), "ja-JP", "east_asia", {
        "name promised, not given": '新社名 OR 社名変更 OR 新ブランド',
        "deal": '買収完了 OR 経営統合 OR 合併',
        "carve-out or spin-off": '分社化 OR 事業分離 OR 子会社化',
        "joint venture": '合弁会社 OR 合弁',
        "rebrand": 'ブランド刷新 OR リブランディング'}),
    Language("zh", "Chinese", ("zh-TW", "TW", "TW:zh-Hant"), "zh-CN", "east_asia", {
        "name promised, not given": '更名 OR 新名称 OR 新品牌',
        "deal": '完成收购 OR 合并 OR 并购',
        "carve-out or spin-off": '分拆 OR 剥离 OR 独立公司',
        "joint venture": '合资公司 OR 合资',
        "rebrand": '品牌升级 OR 品牌重塑'}),
]}

# industry words per domain, per language (kept short: an OR-group)
INDUSTRY_LOCAL: dict[str, dict[str, str]] = {
    "pharma": {"de": "Pharma OR Biotech", "fr": "pharmaceutique OR biotech", "es": "farmacéutica OR biotecnología",
               "pt": "farmacêutica OR biotecnologia", "it": "farmaceutica OR biotech", "ja": "製薬 OR バイオ", "zh": "制药 OR 生物"},
    "medical": {"de": "Medizintechnik OR Klinik", "fr": "dispositif médical OR hôpital", "es": "dispositivos médicos OR hospital",
                "pt": "dispositivos médicos OR hospital", "it": "dispositivi medici OR ospedale", "ja": "医療機器 OR 病院", "zh": "医疗器械 OR 医院"},
    "tech": {"de": "Software OR KI", "fr": "logiciel OR IA", "es": "software OR IA", "pt": "software OR IA",
             "it": "software OR IA", "ja": "ソフトウェア OR AI", "zh": "软件 OR 人工智能"},
    "phones": {"de": "Smartphone OR Handy", "fr": "smartphone OR mobile", "es": "smartphone OR móvil", "pt": "smartphone OR celular",
               "it": "smartphone OR cellulare", "ja": "スマートフォン OR 携帯", "zh": "智能手机 OR 手机"},
    "automobile": {"de": "Autohersteller OR Zulieferer", "fr": "constructeur automobile OR équipementier", "es": "automotriz OR fabricante de autos",
                   "pt": "montadora OR autopeças", "it": "casa automobilistica OR componentistica", "ja": "自動車 OR 部品メーカー", "zh": "汽车 OR 车企"},
    "hospitality": {"de": "Hotel OR Reise", "fr": "hôtel OR voyage", "es": "hotel OR viajes", "pt": "hotel OR viagens",
                    "it": "hotel OR viaggi", "ja": "ホテル OR 旅行", "zh": "酒店 OR 旅游"},
    "industrial": {"de": "Industrie OR Chemie", "fr": "industrie OR chimie", "es": "industria OR química", "pt": "indústria OR química",
                   "it": "industria OR chimica", "ja": "製造業 OR 化学", "zh": "制造业 OR 化工"},
}


def google_edition(region_id: str) -> tuple[str, str, str]:
    return REGIONS[region_id].google if region_id in REGIONS else REGIONS["us"].google


def bing_market(region_id: str) -> str:
    return REGIONS[region_id].bing if region_id in REGIONS else "en-US"
