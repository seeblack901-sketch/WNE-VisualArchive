"""Case records: the Israel-linked case table, structured for search.

Status vocabulary is deliberate and separates what is documented from what is
alleged, so a single status never overstates the evidence:
    Confirmed         - the underlying event and the Israel link are documented
    Partly confirmed - part is documented, part is disputed
    Alleged/disputed  - the claim is contested or unproven

Every row keeps its source so a reader can verify the claim independently.
"""

CASE_RECORDS = [
 dict(event_id="uss-liberty", name="USS Liberty attack", years="1967", y0=1967, y1=1967,
  actors="Israeli air force and navy; NSA",
  what="Israeli forces attacked a US spy ship, killing 34 Americans. Israel says it misidentified the ship; some senior US officials believed the attack was deliberate.",
  israel="Israeli state", status="Partly confirmed", source="en.wikipedia.org",
  note="The attack and the deaths are documented. Intent remains disputed."),

 dict(event_id="numec", name="NUMEC uranium diversion", years="1965-80s", y0=1965, y1=1985,
  actors="NUMEC (Apollo, PA)",
  what="About 100 kg of highly enriched uranium went missing; investigated as possible diversion to Israel's weapons program, never proven.",
  israel="Israeli state", status="Alleged / disputed", source="en.wikipedia.org",
  note="The inventory discrepancy and the investigation are documented. Diversion to Israel remains unproven."),

 dict(event_id="pollard", name="Pollard espionage", years="1984-85", y0=1984, y1=1985,
  actors="Jonathan Pollard; Israel's Lakam",
  what="A Navy analyst passed a huge volume of classified documents to Israel. He got a life sentence, was released in 2015 and moved to Israel.",
  israel="Israeli state", status="Confirmed", source="nsarchive2.gwu.edu"),

 dict(event_id="iran-contra", name="Iran-Contra", years="1985-87", y0=1985, y1=1987,
  actors="NSC (North, Poindexter), CIA (Casey), Israeli intermediaries",
  what="Secret arms sales to Iran, with profits sent to the Contras despite a ban by Congress. 14 people were charged; Bush pardoned six in 1992.",
  israel="Israel linked", status="Confirmed", source="irp.fas.org"),

 dict(event_id="government-influence", name="ADL spying case (San Francisco)", years="1993", y0=1993, y1=1993,
  actors="Anti-Defamation League; informant Roy Bullock; SFPD officer Tom Gerard",
  what="Police seized ADL files on about 10,000 people and 950 groups, including anti-apartheid, Arab-American and left and right groups, some taken from confidential police records. There were no indictments; the ADL paid $75,000 in a settlement with the DA and later settled civil suits.",
  israel="Pro-Israel US group", status="Confirmed", source="en.wikipedia.org"),

 dict(event_id="gwot", name="Office of Special Plans and Iraq WMD", years="2002-03", y0=2002, y1=2003,
  actors="Pentagon (Feith), Vice President's office",
  what="A Pentagon unit pushed 'alternative' prewar intelligence; a 2007 DoD Inspector General report called some of it inappropriate. No WMD stockpiles were found.",
  israel="Israel linked", status="Confirmed", source="en.wikipedia.org",
  note="The unit and the Inspector General finding are documented. Israeli direction is inferred, not stated."),

 dict(event_id="aipac-franklin", name="AIPAC-Franklin classified-info case", years="2004-09", y0=2004, y1=2009,
  actors="Pentagon analyst Lawrence Franklin; AIPAC staff Rosen and Weissman",
  what="Franklin pleaded guilty to passing classified information. Charges against the two AIPAC staffers were dropped in 2009.",
  israel="Pro-Israel US group", status="Partly confirmed", source="en.wikipedia.org"),

 dict(event_id="government-influence", name="Epstein network and the 2008 plea deal", years="1990s-2025", y0=1990, y1=2025,
  actors="Epstein, Maxwell, DOJ",
  what="The 2008 non-prosecution deal was confirmed; a 2020 DOJ review found 'poor judgment'. Maxwell was convicted in 2021. Claims that Epstein worked for an intelligence agency are unproven; a 2025 DOJ/FBI memo said no 'client list' was found.",
  israel="Israel linked", status="Partly confirmed", source="justice.gov",
  note="The plea deal and Maxwell's conviction are documented. The intelligence-agency claim is not established."),

 dict(event_id="government-influence", name="Fulbright hearings on Jewish Agency funding of the AZC", years="1962-63", y0=1962, y1=1963,
  actors="Senate Foreign Relations Committee; Jewish Agency-American Section; American Zionist Council",
  what="Hearings documented $5.1 million in Jewish Agency payments to the American Zionist Council (1955-62) used for US public relations and lobbying. The Justice Department began requiring itemized reporting under FARA after the committee raised it.",
  israel="Israel linked", status="Confirmed", source="israellobby.org"),

 dict(event_id="aipac-campaign", name="AIPAC and the FARA dispute", years="1953-", y0=1953, y1=2026,
  actors="AIPAC (founded as AZCPA)",
  what="Founder Isaiah Kenen set up a separate lobby in 1953-54 partly over foreign-agent concerns. Sen. Fulbright and others argued AIPAC should register under FARA; AIPAC says it is a US lobby funded by private donors with no foreign principal.",
  israel="Pro-Israel US group", status="Partly confirmed", source="en.wikipedia.org",
  note="The dispute and the FARA question are documented. AIPAC denies a foreign principal."),

 dict(event_id="kadish-espionage", name="Ben-Ami Kadish espionage", years="1979-2008", y0=1979, y1=2008,
  actors="Ex-Army engineer Ben-Ami Kadish; Israeli handler Yosef Yagur",
  what="Kadish admitted giving Israel classified documents on nuclear weapons, missile defense and the F-15 in the 1980s. He pleaded guilty in 2008 as an unregistered agent; Yagur was also Pollard's handler.",
  israel="Israeli state", status="Confirmed", source="en.wikipedia.org"),

 dict(event_id="government-influence", name="Israeli 'art students'", years="2000-01", y0=2000, y1=2001,
  actors="Young Israeli nationals; DEA",
  what="A leaked DEA memo described Israelis posing as art students visiting federal offices and agents' homes. Some were deported for visa violations; no espionage charges were brought.",
  israel="Israel linked", status="Alleged / disputed", source="en.wikipedia.org",
  note="The DEA memo and the deportations are documented. Espionage charges were never brought."),

 dict(event_id="gwot", name="Five 'dancing Israelis' (9/11)", years="2001", y0=2001, y1=2001,
  actors="Five Israeli movers; FBI",
  what="Five Israelis seen reacting to the burning towers were detained. After a two-month investigation the FBI concluded they had no prior knowledge; they were deported. Claims of Mossad foreknowledge are unproven.",
  israel="Israel linked", status="Alleged / disputed", source="en.wikipedia.org",
  note="The detention and the FBI conclusion are documented. Mossad foreknowledge is not established."),

 dict(event_id="media-influence", name="Fox News series on Israeli telecom firms", years="2001", y0=2001, y1=2001,
  actors="Fox News (Carl Cameron); Amdocs, Comverse",
  what="A Fox series reported officials' concerns that Israeli-linked firms handling phone billing and wiretap equipment could compromise US communications. No charges followed.",
  israel="Israeli private firm", status="Alleged / disputed", source="en.wikipedia.org"),

 dict(event_id="aipac-franklin", name="Jane Harman wiretap", years="2005-09", y0=2005, y1=2009,
  actors="Rep. Jane Harman; a suspected Israeli agent",
  what="A reported NSA intercept caught Harman allegedly agreeing to seek leniency for the AIPAC defendants in return for help with a committee post. She denied wrongdoing; no charges followed.",
  israel="Israel linked", status="Alleged / disputed", source="en.wikipedia.org",
  note="The reported intercept is not public. No charges were brought and Harman denied wrongdoing."),

 dict(event_id="government-influence", name="NSA raw-intelligence sharing with Israel", years="2009-13", y0=2009, y1=2013,
  actors="NSA, Israeli SIGINT (Unit 8200)",
  what="A Snowden document showed the NSA shared raw intercepts with Israel that could include Americans' communications, under a memorandum of understanding.",
  israel="Israeli state", status="Confirmed", source="theguardian.com"),

 dict(event_id="government-influence", name="Israeli spying on the US (GAO, Iran talks, StingRays)", years="1996-2019", y0=1996, y1=2019,
  actors="Israeli intelligence services",
  what="A 1996 GAO report called Israel the most aggressive ally spying on the US. The WSJ (2015) reported Israel spied on the Iran nuclear talks; Politico (2019) reported US officials concluded Israel likely planted cellphone-surveillance devices near the White House. Israel denies spying on the US.",
  israel="Israeli state", status="Partly confirmed", source="politico.com",
  note="The GAO finding and the reported Iran-talk spying are documented. The StingRay placement is an official conclusion reported by Politico; Israel denies the programme."),

 dict(event_id="government-influence", name="Epstein-Ehud Barak ties and intelligence claims", years="2003-19", y0=2003, y1=2019,
  actors="Jeffrey Epstein; ex-PM Ehud Barak",
  what="Barak met Epstein dozens of times; they were linked through Carbyne (formerly Reporty), an Israeli startup Barak chaired that Epstein helped fund. Claims that Epstein worked for Israeli intelligence are unproven.",
  israel="Israel linked", status="Alleged / disputed", source="en.wikipedia.org",
  note="The meetings and the Carbyne link are documented. The intelligence claim is not established."),

 dict(event_id="government-influence", name="STOIC campaign targeting US lawmakers", years="2023-24", y0=2023, y1=2024,
  actors="Israel's Ministry of Diaspora Affairs; STOIC (Tel Aviv)",
  what="The ministry paid about $2 million for a covert campaign using hundreds of fake accounts posing as Americans to pressure more than 100 US lawmakers on the Gaza war. Meta and OpenAI took down parts of it (NYT, June 2024).",
  israel="Israeli state", status="Confirmed", source="nytimes.com"),

 dict(event_id="government-influence", name="Anti-BDS state laws", years="2015-", y0=2015, y1=2026,
  actors="State legislatures; pro-Israel advocacy groups",
  what="As of 2024, 38 states had passed bills or executive orders to discourage boycotts of Israel, mostly by barring state contracts. Several were challenged on First Amendment grounds, with mixed rulings.",
  israel="Pro-Israel US group", status="Confirmed", source="en.wikipedia.org"),

 dict(event_id="media-influence", name="'The Lobby-USA' undercover footage", years="2016-18", y0=2016, y1=2018,
  actors="Israel on Campus Coalition, FDD and other groups (filmed)",
  what="An Al Jazeera reporter filmed pro-Israel advocates describing monitoring of student activists; an ICC executive said it coordinates with Israel's Ministry of Strategic Affairs. The film was shelved after Qatari leaders reassured US Jewish groups, and it leaked in 2018.",
  israel="Pro-Israel US group", status="Partly confirmed", source="en.wikipedia.org",
  note="The footage and the ICC coordination claim are documented. Shelving is documented as reported, not adjudicated."),

 dict(event_id="media-influence", name="Canary Mission blacklist", years="2014-", y0=2014, y1=2026,
  actors="Canary Mission (anonymous)",
  what="An anonymous site profiling students and professors it calls anti-Israel. Its funding was traced in 2018 to a San Francisco federation-supported foundation and an Israeli charity; Israel has been accused of using its profiles at the border.",
  israel="Pro-Israel US group", status="Confirmed", source="en.wikipedia.org",
  note="The site and its funding chain are documented. Border use is an accusation, not an established finding."),
]
