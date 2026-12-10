"""Countries for the student's profile: ISO code, name, usual currency and world region.

The region is the student's neighbourhood for the novelty signal ("works with an author in your region")
and for the field scan. Regions follow the UN geoscheme, except that Southern Asia uses the SAARC
grouping (Iran is counted in Western Asia), which is how South Asian journals and reviews usually group it.
"""
from __future__ import annotations

_TABLE = """
AF|Afghanistan|AFN|Southern Asia
AL|Albania|ALL|Southern Europe
DZ|Algeria|DZD|Northern Africa
AD|Andorra|EUR|Southern Europe
AO|Angola|AOA|Middle Africa
AG|Antigua and Barbuda|XCD|Caribbean
AR|Argentina|ARS|South America
AM|Armenia|AMD|Western Asia
AU|Australia|AUD|Australia and New Zealand
AT|Austria|EUR|Western Europe
AZ|Azerbaijan|AZN|Western Asia
BS|Bahamas|BSD|Caribbean
BH|Bahrain|BHD|Western Asia
BD|Bangladesh|BDT|Southern Asia
BB|Barbados|BBD|Caribbean
BY|Belarus|BYN|Eastern Europe
BE|Belgium|EUR|Western Europe
BZ|Belize|BZD|Central America
BJ|Benin|XOF|Western Africa
BT|Bhutan|BTN|Southern Asia
BO|Bolivia|BOB|South America
BA|Bosnia and Herzegovina|BAM|Southern Europe
BW|Botswana|BWP|Southern Africa
BR|Brazil|BRL|South America
BN|Brunei|BND|South-eastern Asia
BG|Bulgaria|BGN|Eastern Europe
BF|Burkina Faso|XOF|Western Africa
BI|Burundi|BIF|Eastern Africa
CV|Cabo Verde|CVE|Western Africa
KH|Cambodia|KHR|South-eastern Asia
CM|Cameroon|XAF|Middle Africa
CA|Canada|CAD|Northern America
CF|Central African Republic|XAF|Middle Africa
TD|Chad|XAF|Middle Africa
CL|Chile|CLP|South America
CN|China|CNY|Eastern Asia
CO|Colombia|COP|South America
KM|Comoros|KMF|Eastern Africa
CG|Congo|XAF|Middle Africa
CD|Congo (Democratic Republic)|CDF|Middle Africa
CR|Costa Rica|CRC|Central America
CI|Cote d'Ivoire|XOF|Western Africa
HR|Croatia|EUR|Southern Europe
CU|Cuba|CUP|Caribbean
CY|Cyprus|EUR|Western Asia
CZ|Czechia|CZK|Eastern Europe
DK|Denmark|DKK|Northern Europe
DJ|Djibouti|DJF|Eastern Africa
DM|Dominica|XCD|Caribbean
DO|Dominican Republic|DOP|Caribbean
EC|Ecuador|USD|South America
EG|Egypt|EGP|Northern Africa
SV|El Salvador|USD|Central America
GQ|Equatorial Guinea|XAF|Middle Africa
ER|Eritrea|ERN|Eastern Africa
EE|Estonia|EUR|Northern Europe
SZ|Eswatini|SZL|Southern Africa
ET|Ethiopia|ETB|Eastern Africa
FJ|Fiji|FJD|Melanesia
FI|Finland|EUR|Northern Europe
FR|France|EUR|Western Europe
GA|Gabon|XAF|Middle Africa
GM|Gambia|GMD|Western Africa
GE|Georgia|GEL|Western Asia
DE|Germany|EUR|Western Europe
GH|Ghana|GHS|Western Africa
GR|Greece|EUR|Southern Europe
GD|Grenada|XCD|Caribbean
GT|Guatemala|GTQ|Central America
GN|Guinea|GNF|Western Africa
GW|Guinea-Bissau|XOF|Western Africa
GY|Guyana|GYD|South America
HT|Haiti|HTG|Caribbean
HN|Honduras|HNL|Central America
HK|Hong Kong|HKD|Eastern Asia
HU|Hungary|HUF|Eastern Europe
IS|Iceland|ISK|Northern Europe
IN|India|INR|Southern Asia
ID|Indonesia|IDR|South-eastern Asia
IR|Iran|IRR|Western Asia
IQ|Iraq|IQD|Western Asia
IE|Ireland|EUR|Northern Europe
IL|Israel|ILS|Western Asia
IT|Italy|EUR|Southern Europe
JM|Jamaica|JMD|Caribbean
JP|Japan|JPY|Eastern Asia
JO|Jordan|JOD|Western Asia
KZ|Kazakhstan|KZT|Central Asia
KE|Kenya|KES|Eastern Africa
KI|Kiribati|AUD|Micronesia
KW|Kuwait|KWD|Western Asia
KG|Kyrgyzstan|KGS|Central Asia
LA|Laos|LAK|South-eastern Asia
LV|Latvia|EUR|Northern Europe
LB|Lebanon|LBP|Western Asia
LS|Lesotho|LSL|Southern Africa
LR|Liberia|LRD|Western Africa
LY|Libya|LYD|Northern Africa
LI|Liechtenstein|CHF|Western Europe
LT|Lithuania|EUR|Northern Europe
LU|Luxembourg|EUR|Western Europe
MG|Madagascar|MGA|Eastern Africa
MW|Malawi|MWK|Eastern Africa
MY|Malaysia|MYR|South-eastern Asia
MV|Maldives|MVR|Southern Asia
ML|Mali|XOF|Western Africa
MT|Malta|EUR|Southern Europe
MH|Marshall Islands|USD|Micronesia
MR|Mauritania|MRU|Western Africa
MU|Mauritius|MUR|Eastern Africa
MX|Mexico|MXN|Central America
FM|Micronesia|USD|Micronesia
MD|Moldova|MDL|Eastern Europe
MC|Monaco|EUR|Western Europe
MN|Mongolia|MNT|Eastern Asia
ME|Montenegro|EUR|Southern Europe
MA|Morocco|MAD|Northern Africa
MZ|Mozambique|MZN|Eastern Africa
MM|Myanmar|MMK|South-eastern Asia
NA|Namibia|NAD|Southern Africa
NR|Nauru|AUD|Micronesia
NP|Nepal|NPR|Southern Asia
NL|Netherlands|EUR|Western Europe
NZ|New Zealand|NZD|Australia and New Zealand
NI|Nicaragua|NIO|Central America
NE|Niger|XOF|Western Africa
NG|Nigeria|NGN|Western Africa
KP|North Korea|KPW|Eastern Asia
MK|North Macedonia|MKD|Southern Europe
NO|Norway|NOK|Northern Europe
OM|Oman|OMR|Western Asia
PK|Pakistan|PKR|Southern Asia
PW|Palau|USD|Micronesia
PS|Palestine|ILS|Western Asia
PA|Panama|PAB|Central America
PG|Papua New Guinea|PGK|Melanesia
PY|Paraguay|PYG|South America
PE|Peru|PEN|South America
PH|Philippines|PHP|South-eastern Asia
PL|Poland|PLN|Eastern Europe
PT|Portugal|EUR|Southern Europe
QA|Qatar|QAR|Western Asia
RO|Romania|RON|Eastern Europe
RU|Russia|RUB|Eastern Europe
RW|Rwanda|RWF|Eastern Africa
KN|Saint Kitts and Nevis|XCD|Caribbean
LC|Saint Lucia|XCD|Caribbean
VC|Saint Vincent and the Grenadines|XCD|Caribbean
WS|Samoa|WST|Polynesia
SM|San Marino|EUR|Southern Europe
ST|Sao Tome and Principe|STN|Middle Africa
SA|Saudi Arabia|SAR|Western Asia
SN|Senegal|XOF|Western Africa
RS|Serbia|RSD|Southern Europe
SC|Seychelles|SCR|Eastern Africa
SL|Sierra Leone|SLE|Western Africa
SG|Singapore|SGD|South-eastern Asia
SK|Slovakia|EUR|Eastern Europe
SI|Slovenia|EUR|Southern Europe
SB|Solomon Islands|SBD|Melanesia
SO|Somalia|SOS|Eastern Africa
ZA|South Africa|ZAR|Southern Africa
KR|South Korea|KRW|Eastern Asia
SS|South Sudan|SSP|Eastern Africa
ES|Spain|EUR|Southern Europe
LK|Sri Lanka|LKR|Southern Asia
SD|Sudan|SDG|Northern Africa
SR|Suriname|SRD|South America
SE|Sweden|SEK|Northern Europe
CH|Switzerland|CHF|Western Europe
SY|Syria|SYP|Western Asia
TW|Taiwan|TWD|Eastern Asia
TJ|Tajikistan|TJS|Central Asia
TZ|Tanzania|TZS|Eastern Africa
TH|Thailand|THB|South-eastern Asia
TL|Timor-Leste|USD|South-eastern Asia
TG|Togo|XOF|Western Africa
TO|Tonga|TOP|Polynesia
TT|Trinidad and Tobago|TTD|Caribbean
TN|Tunisia|TND|Northern Africa
TR|Turkiye|TRY|Western Asia
TM|Turkmenistan|TMT|Central Asia
TV|Tuvalu|AUD|Polynesia
UG|Uganda|UGX|Eastern Africa
UA|Ukraine|UAH|Eastern Europe
AE|United Arab Emirates|AED|Western Asia
GB|United Kingdom|GBP|Northern Europe
US|United States|USD|Northern America
UY|Uruguay|UYU|South America
UZ|Uzbekistan|UZS|Central Asia
VU|Vanuatu|VUV|Melanesia
VE|Venezuela|VES|South America
VN|Vietnam|VND|South-eastern Asia
YE|Yemen|YER|Western Asia
ZM|Zambia|ZMW|Eastern Africa
ZW|Zimbabwe|ZWG|Eastern Africa
"""

COUNTRIES: dict[str, dict] = {}
for _line in _TABLE.strip().splitlines():
    _code, _name, _cur, _region = _line.split("|")
    COUNTRIES[_code] = {"code": _code, "name": _name, "currency": _cur, "region": _region}

# Sub-national regions offered as a starting list (the student can edit them). Only countries the app
# has been used in so far; others start empty and the student types their own.
SUBNATIONAL = {
    "PK": {"label": "Province", "regions": ["Punjab", "Sindh", "Khyber Pakhtunkhwa", "Balochistan", "Gilgit-Baltistan",
                                            "Azad Jammu and Kashmir", "Islamabad Capital Territory"],
           "aliases": {"kp": "Khyber Pakhtunkhwa", "kpk": "Khyber Pakhtunkhwa", "nwfp": "Khyber Pakhtunkhwa",
                       "ajk": "Azad Jammu and Kashmir", "azad kashmir": "Azad Jammu and Kashmir",
                       "ict": "Islamabad Capital Territory", "islamabad": "Islamabad Capital Territory",
                       "gb": "Gilgit-Baltistan", "gilgit baltistan": "Gilgit-Baltistan", "fata": "Khyber Pakhtunkhwa"}},
}


def country(code: str | None) -> dict:
    """The country for an ISO code; unknown codes raise KeyError."""
    return COUNTRIES[(code or "").strip().upper()]


def region_codes(code: str) -> list[str]:
    """ISO codes of every country in the same world region, the country itself included."""
    region = country(code)["region"]
    return [c for c, d in COUNTRIES.items() if d["region"] == region]


def listing() -> list[dict]:
    return sorted(COUNTRIES.values(), key=lambda d: d["name"])
