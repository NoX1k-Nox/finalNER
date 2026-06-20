#!/usr/bin/env python3
"""Append 70 multilingual news articles (IDs 1099-1168) to documents.json."""

import json
import uuid
from pathlib import Path

DOCS_PATH = Path(__file__).parent / "documents.json"


ARTICLES = {
    "en": [
        {
            "title": "Sberbank Reports Record Q1 Profit Despite Western Pressure",
            "text": (
                "Sberbank, Russia's largest lender, announced a record net profit for the first quarter of 2026, "
                "defying expectations amid sustained Western sanctions. CEO Herman Gref attributed the results to "
                "aggressive digital transformation and expansion into Asian markets. The bank processed over 12 trillion "
                "rubles in transactions during the period, with retail lending growing by 18% year-on-year. Gref said "
                "the bank's AI-driven risk management systems had significantly reduced non-performing loan ratios. "
                "Analysts noted that Sberbank's pivot toward domestic and Chinese partners has partially offset the "
                "loss of European correspondent banking relationships. The bank plans to open representative offices "
                "in Beijing and Dubai by the end of 2026. Critics argue the profitability masks structural vulnerabilities "
                "tied to Russia's isolated financial system. Sberbank shares rose 3.4% on the Moscow Exchange following "
                "the announcement, reaching their highest level since February 2022."
            ),
            "date": "2026-04-08",
            "feed_ids": [101],
            "lang": "en",
        },
        {
            "title": "Gazprom Seals Expanded Gas Framework with CNPC",
            "text": (
                "Gazprom CEO Alexei Miller signed an expanded gas supply framework with China National Petroleum "
                "Corporation (CNPC) in Beijing on Tuesday, committing to deliver an additional 10 billion cubic metres "
                "annually through the Power of Siberia pipeline network by 2028. The deal underscores Russia's strategic "
                "pivot eastward following the collapse of European gas relations. Miller called the agreement 'a "
                "cornerstone of Eurasian energy security.' CNPC officials confirmed that pricing terms reflect "
                "long-term market projections indexed to Asian LNG benchmarks. Environmental groups raised concerns "
                "about the expansion of Siberian extraction zones and potential methane leakage. The agreement also "
                "includes a feasibility study for a second trunk pipeline, potentially connecting West Siberian fields "
                "to northeastern China. European energy ministers declined to comment, citing ongoing diversification "
                "away from Russian gas supplies."
            ),
            "date": "2026-04-14",
            "feed_ids": [101, 102],
            "lang": "en",
        },
        {
            "title": "Bank of Russia Holds Rate at 21% as Inflation Eases",
            "text": (
                "The Bank of Russia kept its key interest rate unchanged at 21% following its April board meeting, "
                "Governor Elvira Nabiullina signalling a cautious approach as inflation shows early signs of moderation. "
                "Consumer prices rose 9.1% year-on-year in March, down from 9.7% in February, driven by slower food "
                "price growth and a slight ruble appreciation. Nabiullina acknowledged that the pace of disinflation "
                "remains fragile and that geopolitical uncertainties continue to complicate the monetary transmission "
                "mechanism. The regulator revised its 2026 GDP growth forecast upward to 1.8% from 1.4%, citing "
                "stronger-than-expected defence and infrastructure spending. Analysts at several domestic banks "
                "predicted the first rate cut would come no earlier than September. The ruble traded at 89.4 per "
                "dollar following the announcement, broadly stable compared to the previous week."
            ),
            "date": "2026-04-25",
            "feed_ids": [101],
            "lang": "en",
        },
        {
            "title": "Rosneft Eyes Arctic Shelf Expansion with Indian Partners",
            "text": (
                "Rosneft CEO Igor Sechin confirmed that the company is in advanced discussions with India's ONGC Videsh "
                "regarding a joint development programme for two Arctic shelf licence blocks in the Kara Sea. Speaking "
                "at an industry forum in Moscow, Sechin said the partnership would allow Russia to leverage Indian "
                "capital and technical expertise while maintaining operational control. ONGC representatives indicated "
                "that investment terms were under review by India's Ministry of Petroleum. The Kara Sea blocks are "
                "estimated to hold reserves of up to 4 billion barrels of oil equivalent. Environmental regulators "
                "have not yet completed impact assessments for the area. Sechin dismissed Western criticism of the "
                "project as politically motivated interference in sovereign energy development. Norway's coastguard "
                "has reportedly increased monitoring of shipping lanes near the disputed maritime boundary."
            ),
            "date": "2026-05-02",
            "feed_ids": [101, 102],
            "lang": "en",
        },
        {
            "title": "Yandex Completes Restructuring, Plans Global AI Push",
            "text": (
                "Yandex has finalised its corporate restructuring, separating Russian-market operations from its "
                "international AI and cloud business units headquartered in the Netherlands and the UAE. The company "
                "announced a new international brand identity and plans to list its AI division on the Nasdaq within "
                "eighteen months. The Russian arm, retaining the Yandex name domestically, will continue operating "
                "search, ride-hailing, and e-commerce services. International investors expressed cautious optimism "
                "about the separation, noting that it insulates the global AI business from Russian regulatory risk. "
                "The company's large language model, YandexGPT, has attracted partnerships with universities in "
                "Singapore and Germany. Critics questioned whether a clean separation was truly achievable given "
                "shared data infrastructure. Staff relocations from Moscow to Dubai and Tbilisi continue."
            ),
            "date": "2026-05-09",
            "feed_ids": [101],
            "lang": "en",
        },
        {
            "title": "Trump and Putin Hold Second Phone Call in Two Months",
            "text": (
                "US President Donald Trump spoke by telephone with Russian President Vladimir Putin for the second "
                "time this year, according to a brief White House readout. The call lasted approximately 90 minutes "
                "and covered Ukraine, arms control, and bilateral economic relations. Trump described the conversation "
                "as 'very productive' and indicated that technical working groups would be established to explore "
                "confidence-building measures. The Kremlin's statement mirrored the positive framing, with Putin "
                "reportedly stressing Russia's conditions for any ceasefire arrangement. European allies, including "
                "Estonian Prime Minister Kaja Kallas, expressed concern that negotiations were proceeding without "
                "adequate consultation with NATO partners. French President Emmanuel Macron convened an emergency "
                "call with EU foreign policy chief Kaja Kallas later in the day. No joint statement was issued."
            ),
            "date": "2026-04-17",
            "feed_ids": [102],
            "lang": "en",
        },
        {
            "title": "OPEC+ Maintains Output Cuts Amid Market Uncertainty",
            "text": (
                "OPEC+ members agreed to maintain existing production cuts through the third quarter of 2026 after "
                "a virtual ministerial meeting chaired by Russia's Deputy Prime Minister Alexander Novak. Oil markets "
                "had been expecting a partial rollback of the cuts, and Brent crude jumped 2.1% following the "
                "announcement to trade above $82 per barrel. Novak stated that the alliance would reassess volumes "
                "quarterly based on demand data from Asian importers. Saudi Arabia's energy minister stressed the "
                "need for full member compliance, noting that several countries had exceeded their quotas in recent "
                "months. Analysts said the decision reflects concern about slowing Chinese industrial activity and "
                "a surge in non-OPEC supply from the United States and Guyana. Iraq and Kazakhstan face additional "
                "pressure to compensate for past overproduction."
            ),
            "date": "2026-05-06",
            "feed_ids": [101, 102],
            "lang": "en",
        },
        {
            "title": "G7 Agrees New Sanctions Package Targeting Russian Finance",
            "text": (
                "G7 finance ministers reached agreement on a new package of sanctions targeting Russian financial "
                "institutions and third-country intermediaries facilitating sanctions evasion. The measures, announced "
                "after a two-day summit in Stresa, include secondary sanctions threats against banks in jurisdictions "
                "that process significant volumes of restricted Russian transactions. German Chancellor Friedrich Merz, "
                "chairing the summit, called the package 'a significant tightening of the economic vice.' The package "
                "targets 34 additional individuals and 18 entities. Russia's Finance Minister Anton Siluanov dismissed "
                "the announcement as 'economic aggression that will ultimately harm Western consumers.' Analysts noted "
                "that enforcement will depend heavily on compliance by major emerging-market banking systems."
            ),
            "date": "2026-05-14",
            "feed_ids": [102],
            "lang": "en",
        },
        {
            "title": "Rosatom Signs Nuclear Plant Deal with Central Asian State",
            "text": (
                "Rosatom has signed a construction contract for a 2.4 GW nuclear power plant with a Central Asian "
                "government, the company's seventh international project currently in development. The agreement "
                "covers the full project lifecycle including fuel supply, operator training, and waste management. "
                "Rosatom Director-General Alexei Likhachev said the plant will reduce the country's dependence on "
                "coal and natural gas while providing stable baseload electricity. The International Atomic Energy "
                "Agency confirmed it had been notified of the agreement and will conduct a pre-project safety review. "
                "Western competitors including EDF and Westinghouse had also submitted bids. Environmental advocates "
                "urged greater transparency regarding waste disposal arrangements. The plant is scheduled to begin "
                "commercial operation in 2034."
            ),
            "date": "2026-04-22",
            "feed_ids": [101, 102],
            "lang": "en",
        },
        {
            "title": "Lavrov Holds Talks with Indian and Chinese Counterparts",
            "text": (
                "Russian Foreign Minister Sergei Lavrov met separately with his Indian and Chinese counterparts on "
                "the sidelines of an Asian security conference, reinforcing what Moscow calls the 'multipolar world "
                "order.' Lavrov's discussions with India's External Affairs Minister focused on expanding bilateral "
                "trade in local currencies and resolving outstanding payments related to Russian oil purchases. With "
                "his Chinese counterpart, Lavrov discussed coordination on UN Security Council matters and the "
                "potential broadening of the Shanghai Cooperation Organisation's agenda. Prime Minister Narendra Modi "
                "did not attend the conference but sent a written message that Lavrov described as 'warm and "
                "constructive.' Western diplomats noted with concern the increasing frequency of such trilateral "
                "consultations. No joint communiqué was issued."
            ),
            "date": "2026-05-19",
            "feed_ids": [102],
            "lang": "en",
        },
    ],
    "de": [
        {
            "title": "Sberbank verzeichnet Rekordgewinn trotz Sanktionsdruck",
            "text": (
                "Die Sberbank, Russlands größtes Kreditinstitut, hat für das erste Quartal 2026 einen Rekordnettogewinn "
                "gemeldet. Vorstandschef German Gref führte das Ergebnis auf die konsequente Digitalisierung und die "
                "Expansion in asiatische Märkte zurück. Die Bank verarbeitete im Berichtszeitraum Transaktionen im "
                "Volumen von über zwölf Billionen Rubel. Der Anteil notleidender Kredite sank dank KI-gestützter "
                "Risikosteuerung auf einen historischen Tiefstand. Analysten wiesen darauf hin, dass die Abkehr von "
                "europäischen Korrespondenzbanken durch chinesische und indische Partner teilweise kompensiert werde. "
                "Gref kündigte die Eröffnung von Repräsentanzen in Peking und Dubai bis Ende 2026 an. Die Aktie der "
                "Sberbank stieg nach der Bekanntgabe um 3,4 Prozent an der Moskauer Börse."
            ),
            "date": "2026-04-09",
            "feed_ids": [101],
            "lang": "de",
        },
        {
            "title": "Gazprom und CNPC weiten Gaslieferungen erheblich aus",
            "text": (
                "Gazprom-Chef Alexei Miller und Vertreter der China National Petroleum Corporation (CNPC) haben in "
                "Peking ein erweitertes Rahmenabkommen unterzeichnet. Demnach sollen bis 2028 zusätzlich zehn "
                "Milliarden Kubikmeter Erdgas jährlich über das Power-of-Siberia-Netz geliefert werden. Miller "
                "bezeichnete den Vertrag als 'Grundpfeiler der eurasischen Energiesicherheit.' Umweltverbände "
                "kritisierten die geplante Ausweitung der Fördergebiete in Sibirien und wiesen auf erhöhte "
                "Methanemissionen hin. Das Abkommen enthält auch eine Machbarkeitsstudie für eine zweite "
                "Hauptpipeline von Westsibirien nach Nordostchina. Europäische Energieminister äußerten sich "
                "nicht zu dem Deal, da die EU ihren Gasimport bereits weitgehend diversifiziert habe."
            ),
            "date": "2026-04-15",
            "feed_ids": [101, 102],
            "lang": "de",
        },
        {
            "title": "Russische Zentralbank hält Leitzins bei 21 Prozent",
            "text": (
                "Die russische Zentralbank hat ihren Leitzins nach ihrer April-Sitzung unverändert bei 21 Prozent "
                "belassen. Gouverneurin Elvira Nabiullina signalisierte eine abwartende Haltung, da die Inflation "
                "erste Anzeichen einer Abschwächung zeige. Die Verbraucherpreise stiegen im März um 9,1 Prozent "
                "gegenüber dem Vorjahr, nach 9,7 Prozent im Februar. Nabiullina warnte, dass die geopolitischen "
                "Unsicherheiten den geldpolitischen Transmissionsmechanismus nach wie vor belasten. Die Prognose "
                "für das BIP-Wachstum 2026 wurde auf 1,8 Prozent angehoben. Mehrere Analysten rechnen mit einer "
                "ersten Zinssenkung frühestens im September 2026. Der Rubel notierte nach der Entscheidung "
                "weitgehend stabil bei 89,4 pro Dollar."
            ),
            "date": "2026-04-25",
            "feed_ids": [101],
            "lang": "de",
        },
        {
            "title": "Rosneft plant Arktis-Erschließung mit indischem Staatskonzern",
            "text": (
                "Rosneft-Chef Igor Setschin bestätigte, dass sein Unternehmen in fortgeschrittenen Gesprächen mit "
                "der indischen ONGC Videsh über ein gemeinsames Entwicklungsprogramm für zwei Lizenzblöcke im "
                "Karasee steht. Bei einem Branchenforum in Moskau erklärte Setschin, die Partnerschaft ermögliche "
                "es Russland, indisches Kapital und technisches Know-how einzusetzen und gleichzeitig die "
                "Betriebskontrolle zu behalten. Die geschätzten Reserven in den Karasee-Blöcken belaufen sich "
                "auf bis zu vier Milliarden Barrel Öläquivalent. Umweltbehörden haben die Umweltverträglichkeits-"
                "prüfungen für das Gebiet noch nicht abgeschlossen. Setschin wies westliche Kritik an dem Projekt "
                "als politisch motiviert zurück."
            ),
            "date": "2026-05-03",
            "feed_ids": [101, 102],
            "lang": "de",
        },
        {
            "title": "Yandex schließt Konzernumbau ab und plant KI-Börsengang",
            "text": (
                "Yandex hat seine Unternehmensumstrukturierung abgeschlossen und den russischen Geschäftsbereich "
                "vom internationalen KI- und Cloud-Segment getrennt. Das internationale Unternehmen, mit Sitz in "
                "den Niederlanden und den Vereinigten Arabischen Emiraten, plant eine Notierung an der Nasdaq "
                "innerhalb der nächsten 18 Monate. Das Sprachmodell YandexGPT hat Partnerschaften mit Universitäten "
                "in Singapur und Deutschland gewonnen. Kritiker bezweifelten, ob eine vollständige Trennung "
                "angesichts gemeinsamer Dateninfrastrukturen möglich sei. Mitarbeiter werden weiterhin von "
                "Moskau nach Dubai und Tiflis verlagert."
            ),
            "date": "2026-05-10",
            "feed_ids": [101],
            "lang": "de",
        },
        {
            "title": "Trump und Putin telefonieren erneut über Ukraine-Krise",
            "text": (
                "US-Präsident Donald Trump hat nach Angaben des Weißen Hauses erneut mit dem russischen Präsidenten "
                "Wladimir Putin telefoniert. Das Gespräch dauerte rund 90 Minuten und umfasste die Ukraine, "
                "Rüstungskontrolle und wirtschaftliche Beziehungen. Trump beschrieb das Gespräch als 'sehr "
                "produktiv.' Die estnische Ministerpräsidentin Kaja Kallas und der französische Präsident Emmanuel "
                "Macron äußerten Bedenken, dass Verhandlungen ohne ausreichende Abstimmung mit den NATO-Partnern "
                "geführt würden. Eine gemeinsame Erklärung der beiden Staatschefs wurde nicht veröffentlicht. "
                "Europäische Diplomaten zeigten sich besorgt über die zunehmende Häufigkeit solcher direkten "
                "Kontakte ohne multilateralen Rahmen."
            ),
            "date": "2026-04-18",
            "feed_ids": [102],
            "lang": "de",
        },
        {
            "title": "OPEC+ verlängert Förderkürzungen bis Ende des dritten Quartals",
            "text": (
                "Die OPEC+-Mitglieder haben auf einer virtuellen Ministerkonferenz unter Leitung des russischen "
                "Vizepremiers Alexander Nowak beschlossen, die bestehenden Produktionskürzungen bis Ende des "
                "dritten Quartals 2026 beizubehalten. Der Brent-Rohölpreis stieg nach der Entscheidung um 2,1 "
                "Prozent auf über 82 Dollar je Barrel. Saudi-Arabiens Energieminister mahnte zur vollständigen "
                "Einhaltung der Quoten, nachdem mehrere Mitglieder zuletzt Überproduktion vermeldet hatten. "
                "Analysten sehen die Entscheidung als Reaktion auf eine schwächelnde chinesische Industrienachfrage "
                "und steigende Nicht-OPEC-Produktion aus den USA und Guyana."
            ),
            "date": "2026-05-07",
            "feed_ids": [101, 102],
            "lang": "de",
        },
        {
            "title": "G7 beschließt neues Sanktionspaket gegen russische Finanzinstitute",
            "text": (
                "Die G7-Finanzminister haben sich auf ein neues Sanktionspaket gegen russische Finanzinstitute und "
                "Drittlandsintermediäre geeinigt, die bei der Sanktionsumgehung helfen. Die Maßnahmen wurden nach "
                "einem zweitägigen Gipfel in Stresa verkündet, dessen Vorsitz Bundeskanzler Friedrich Merz innehatte. "
                "Das Paket umfasst Sekundärsanktionen gegen Banken in Ländern, die erhebliche Volumina gesperrter "
                "russischer Transaktionen abwickeln. 34 Einzelpersonen und 18 Einrichtungen wurden neu gelistet. "
                "Russlands Finanzminister Anton Siluanow bezeichnete die Ankündigung als 'wirtschaftliche Aggression.' "
                "Experten bezweifelten, ob eine wirksame Durchsetzung ohne Kooperation großer Schwellenländer "
                "möglich sei."
            ),
            "date": "2026-05-15",
            "feed_ids": [102],
            "lang": "de",
        },
        {
            "title": "Rosatom unterzeichnet Kernkraftwerk-Vertrag in Zentralasien",
            "text": (
                "Rosatom hat mit einer zentralasiatischen Regierung einen Bauvertrag für ein 2,4-GW-Kernkraftwerk "
                "unterzeichnet. Es handelt sich um das siebte internationale Projekt des russischen Staatskonzerns, "
                "das sich derzeit in der Entwicklung befindet. Rosatom-Generaldirektor Alexei Lichatschow erklärte, "
                "das Kraftwerk werde die Abhängigkeit des Landes von Kohle und Erdgas verringern. Die Internationale "
                "Atomenergiebehörde wurde über das Abkommen informiert und wird eine Sicherheitsprüfung durchführen. "
                "Westliche Konkurrenten wie EDF und Westinghouse hatten ebenfalls Angebote eingereicht. Die "
                "kommerzielle Inbetriebnahme ist für 2034 geplant."
            ),
            "date": "2026-04-23",
            "feed_ids": [101, 102],
            "lang": "de",
        },
        {
            "title": "Lawrow trifft indische und chinesische Kollegen am Rande einer Sicherheitskonferenz",
            "text": (
                "Russlands Außenminister Sergei Lawrow hat am Rande einer asiatischen Sicherheitskonferenz getrennte "
                "Gespräche mit seinen indischen und chinesischen Kollegen geführt. Im Mittelpunkt der Beratungen mit "
                "Indien stand die Ausweitung des bilateralen Handels in lokalen Währungen und die Beilegung offener "
                "Zahlungsfragen im Zusammenhang mit russischen Öllieferungen. Mit dem chinesischen Außenminister "
                "erörterte Lawrow die Koordinierung im UN-Sicherheitsrat und eine mögliche Stärkung der Shanghaier "
                "Organisation für Zusammenarbeit. Premierminister Narendra Modi übermittelte eine schriftliche "
                "Botschaft, die Lawrow als 'warm und konstruktiv' bezeichnete. Westliche Diplomaten zeigten sich "
                "besorgt über die zunehmende Häufigkeit solcher trilateralen Konsultationen."
            ),
            "date": "2026-05-20",
            "feed_ids": [102],
            "lang": "de",
        },
    ],
    "fr": [
        {
            "title": "Sberbank affiche un bénéfice record malgré les sanctions occidentales",
            "text": (
                "La Sberbank, premier établissement bancaire russe, a publié un bénéfice net record pour le premier "
                "trimestre 2026. Son directeur général Herman Gref a attribué ces résultats à la transformation "
                "numérique accélérée et à l'expansion vers les marchés asiatiques. La banque a traité plus de "
                "12 000 milliards de roubles de transactions sur la période, les crédits aux particuliers "
                "progressant de 18 % en glissement annuel. Les systèmes de gestion des risques fondés sur "
                "l'intelligence artificielle ont permis de réduire significativement le taux de créances douteuses. "
                "Gref a annoncé l'ouverture de représentations à Pékin et Dubaï d'ici fin 2026. L'action Sberbank "
                "a bondi de 3,4 % à la Bourse de Moscou après l'annonce."
            ),
            "date": "2026-04-09",
            "feed_ids": [101],
            "lang": "fr",
        },
        {
            "title": "Gazprom et CNPC renforcent leur coopération gazière",
            "text": (
                "Le directeur général de Gazprom, Alexeï Miller, et des représentants de la China National Petroleum "
                "Corporation (CNPC) ont signé à Pékin un accord-cadre élargi prévoyant la livraison de dix milliards "
                "de mètres cubes supplémentaires par an via le réseau Power of Siberia d'ici 2028. Miller a qualifié "
                "l'accord de « pierre angulaire de la sécurité énergétique eurasiatique ». Les associations "
                "environnementales ont exprimé leurs inquiétudes quant à l'extension des zones d'extraction "
                "sibériennes et aux risques de fuites de méthane. L'accord comprend également une étude de "
                "faisabilité pour un deuxième gazoduc reliant la Sibérie occidentale au nord-est de la Chine."
            ),
            "date": "2026-04-15",
            "feed_ids": [101, 102],
            "lang": "fr",
        },
        {
            "title": "La Banque de Russie maintient son taux directeur à 21 %",
            "text": (
                "La Banque de Russie a maintenu son taux directeur à 21 % à l'issue de sa réunion d'avril, la "
                "gouverneure Elvira Nabiullina adoptant une posture prudente alors que l'inflation montre de premiers "
                "signes d'atténuation. Les prix à la consommation ont progressé de 9,1 % en glissement annuel en "
                "mars, contre 9,7 % en février. Nabiullina a reconnu que le processus de désinflation restait "
                "fragile et que les incertitudes géopolitiques compliquaient la transmission de la politique "
                "monétaire. La prévision de croissance du PIB pour 2026 a été révisée à la hausse à 1,8 %. "
                "La première baisse des taux n'est pas attendue avant septembre selon la plupart des analystes."
            ),
            "date": "2026-04-26",
            "feed_ids": [101],
            "lang": "fr",
        },
        {
            "title": "Rosneft engage des discussions avec ONGC pour l'Arctique",
            "text": (
                "Le PDG de Rosneft, Igor Setchine, a confirmé que son entreprise était en négociations avancées avec "
                "l'indien ONGC Videsh pour développer conjointement deux blocs d'exploration dans la mer de Kara. "
                "Setchine a déclaré lors d'un forum énergétique à Moscou que ce partenariat permettrait à la Russie "
                "de bénéficier de capitaux et de savoir-faire indiens tout en conservant le contrôle opérationnel. "
                "Les réserves estimées dans ces blocs atteindraient jusqu'à quatre milliards de barils équivalent "
                "pétrole. Les évaluations d'impact environnemental n'ont pas encore été finalisées. Setchine a "
                "rejeté les critiques occidentales comme politiquement motivées."
            ),
            "date": "2026-05-03",
            "feed_ids": [101, 102],
            "lang": "fr",
        },
        {
            "title": "Yandex finalise sa restructuration et envisage une introduction en Bourse",
            "text": (
                "Yandex a achevé sa restructuration, séparant ses activités russes de ses entités internationales "
                "d'intelligence artificielle et de cloud, dont le siège se trouve aux Pays-Bas et aux Émirats arabes "
                "unis. La société prévoit d'introduire sa division IA au Nasdaq dans les dix-huit mois. Son modèle "
                "de langage YandexGPT a noué des partenariats avec des universités à Singapour et en Allemagne. "
                "Des critiques ont mis en doute la réalité d'une séparation complète en raison des infrastructures "
                "de données partagées. Les relocalisations de personnels de Moscou vers Dubaï et Tbilissi se "
                "poursuivent."
            ),
            "date": "2026-05-10",
            "feed_ids": [101],
            "lang": "fr",
        },
        {
            "title": "Trump et Poutine s'entretiennent par téléphone sur fond de crise ukrainienne",
            "text": (
                "Le président américain Donald Trump s'est entretenu par téléphone avec le président russe Vladimir "
                "Poutine pendant environ 90 minutes, selon la Maison Blanche. L'appel a porté sur l'Ukraine, le "
                "contrôle des armements et les relations économiques bilatérales. Trump a décrit l'échange comme "
                "« très productif ». La Première ministre estonienne Kaja Kallas et le président français Emmanuel "
                "Macron ont exprimé leurs préoccupations face à des négociations conduites sans concertation "
                "suffisante avec les alliés de l'OTAN. Macron a convoqué un appel d'urgence avec les chefs d'État "
                "européens dans la soirée. Aucun communiqué commun n'a été publié."
            ),
            "date": "2026-04-18",
            "feed_ids": [102],
            "lang": "fr",
        },
        {
            "title": "L'OPEP+ maintient ses réductions de production",
            "text": (
                "Les membres de l'OPEP+ ont décidé de maintenir les réductions de production en vigueur jusqu'à "
                "la fin du troisième trimestre 2026, lors d'une réunion ministérielle virtuelle présidée par le "
                "vice-Premier ministre russe Alexandre Novak. Le cours du Brent a bondi de 2,1 % pour dépasser "
                "82 dollars le baril. L'Arabie saoudite a insisté sur la nécessité d'une stricte conformité aux "
                "quotas, plusieurs membres ayant récemment dépassé leur allocation. Les analystes estiment que "
                "la décision reflète les craintes liées à une demande industrielle chinoise en berne et à "
                "l'augmentation de l'offre hors-OPEP en provenance des États-Unis et du Guyana."
            ),
            "date": "2026-05-07",
            "feed_ids": [101, 102],
            "lang": "fr",
        },
        {
            "title": "Le G7 s'accorde sur un nouveau train de sanctions contre la Russie",
            "text": (
                "Les ministres des Finances du G7 se sont accordés sur un nouveau paquet de sanctions ciblant les "
                "établissements financiers russes et les intermédiaires de pays tiers facilitant le contournement "
                "des sanctions. Ces mesures, annoncées après un sommet de deux jours à Stresa présidé par le "
                "chancelier allemand Friedrich Merz, comprennent des sanctions secondaires visant les banques "
                "de pays qui traitent d'importants volumes de transactions russes restreintes. Trente-quatre "
                "personnes et dix-huit entités ont été ajoutées aux listes. Le ministre russe des Finances "
                "Anton Silouanov a qualifié ces mesures d'« agression économique »."
            ),
            "date": "2026-05-15",
            "feed_ids": [102],
            "lang": "fr",
        },
        {
            "title": "Rosatom signe un contrat de centrale nucléaire en Asie centrale",
            "text": (
                "Rosatom a signé un contrat de construction pour une centrale nucléaire de 2,4 GW avec un État "
                "d'Asie centrale, son septième projet international en cours de développement. Le directeur "
                "général de Rosatom, Alexeï Likhatchev, a déclaré que la centrale réduirait la dépendance du "
                "pays au charbon et au gaz. L'Agence internationale de l'énergie atomique a été informée du "
                "contrat et procédera à une revue de sûreté préalable. EDF et Westinghouse avaient également "
                "soumis des offres. La mise en service commerciale est prévue pour 2034."
            ),
            "date": "2026-04-23",
            "feed_ids": [101, 102],
            "lang": "fr",
        },
        {
            "title": "Lavrov rencontre ses homologues indien et chinois lors d'une conférence de sécurité",
            "text": (
                "Le ministre russe des Affaires étrangères Sergueï Lavrov a tenu des entretiens séparés avec ses "
                "homologues indien et chinois en marge d'une conférence de sécurité asiatique. Les discussions "
                "avec l'Inde ont porté sur le développement des échanges bilatéraux en monnaies locales et le "
                "règlement des paiements liés aux achats de pétrole russe. Avec son homologue chinois, Lavrov "
                "a évoqué la coordination au Conseil de sécurité de l'ONU et l'élargissement de l'agenda de "
                "l'Organisation de coopération de Shanghai. Le Premier ministre Narendra Modi, absent, a transmis "
                "un message qu'il a qualifié de « chaleureux et constructif »."
            ),
            "date": "2026-05-20",
            "feed_ids": [102],
            "lang": "fr",
        },
    ],
    "es": [
        {
            "title": "Sberbank registra beneficio récord en el primer trimestre de 2026",
            "text": (
                "Sberbank, el mayor banco de Rusia, anunció un beneficio neto récord en el primer trimestre de 2026, "
                "desafiando las expectativas pese a las sanciones occidentales sostenidas. El consejero delegado "
                "Herman Gref atribuyó los resultados a la transformación digital y la expansión hacia mercados "
                "asiáticos. El banco procesó más de 12 billones de rublos en transacciones durante el período, con "
                "un crecimiento del crédito minorista del 18 % interanual. Los sistemas de gestión de riesgos "
                "basados en inteligencia artificial redujeron significativamente la tasa de créditos morosos. "
                "Gref anunció la apertura de oficinas de representación en Pekín y Dubái antes de finales de 2026. "
                "Las acciones del banco subieron un 3,4 % en la Bolsa de Moscú."
            ),
            "date": "2026-04-09",
            "feed_ids": [101],
            "lang": "es",
        },
        {
            "title": "Gazprom y CNPC amplían el suministro de gas hacia China",
            "text": (
                "El director general de Gazprom, Alexéi Miller, firmó en Pekín un acuerdo marco ampliado con la "
                "China National Petroleum Corporation (CNPC) que prevé el suministro de diez mil millones de metros "
                "cúbicos adicionales anuales a través de la red Power of Siberia para 2028. Miller calificó el "
                "acuerdo de 'piedra angular de la seguridad energética euroasiática'. Los grupos ecologistas "
                "expresaron preocupación por la ampliación de las zonas de extracción en Siberia y el riesgo de "
                "fugas de metano. El acuerdo incluye también un estudio de viabilidad para un segundo gasoducto "
                "troncal entre Siberia Occidental y el noreste de China."
            ),
            "date": "2026-04-15",
            "feed_ids": [101, 102],
            "lang": "es",
        },
        {
            "title": "El Banco de Rusia mantiene los tipos en el 21 % ante la moderación de la inflación",
            "text": (
                "El Banco de Rusia mantuvo su tipo de interés oficial en el 21 % tras su reunión de abril. La "
                "gobernadora Elvira Nabiúllina adoptó una postura cautelosa al constatar que la inflación muestra "
                "signos incipientes de moderación. Los precios al consumo crecieron un 9,1 % interanual en marzo, "
                "frente al 9,7 % de febrero. Nabiúllina reconoció que el proceso desinflacionario sigue siendo "
                "frágil y que las incertidumbres geopolíticas complican la transmisión de la política monetaria. "
                "La previsión de crecimiento del PIB para 2026 se revisó al alza hasta el 1,8 %. Los analistas "
                "no esperan el primer recorte de tipos antes de septiembre."
            ),
            "date": "2026-04-26",
            "feed_ids": [101],
            "lang": "es",
        },
        {
            "title": "Rosneft negocia con ONGC la explotación del Ártico ruso",
            "text": (
                "El director ejecutivo de Rosneft, Ígor Sechin, confirmó que la compañía está en conversaciones "
                "avanzadas con la india ONGC Videsh para desarrollar conjuntamente dos bloques de licencia en el "
                "mar de Kara. Sechin declaró en un foro energético en Moscú que la asociación permitiría a Rusia "
                "aprovechar el capital y la experiencia técnica de la India manteniendo el control operativo. "
                "Las reservas estimadas ascienden a hasta cuatro mil millones de barriles equivalentes de petróleo. "
                "Las evaluaciones de impacto ambiental aún no han concluido. Sechin rechazó las críticas "
                "occidentales como políticamente motivadas."
            ),
            "date": "2026-05-03",
            "feed_ids": [101, 102],
            "lang": "es",
        },
        {
            "title": "Yandex completa su reestructuración y planea salir a Bolsa en EE UU",
            "text": (
                "Yandex ha finalizado su reestructuración corporativa, separando las operaciones del mercado ruso "
                "de sus divisiones internacionales de inteligencia artificial y nube, con sede en los Países Bajos "
                "y los Emiratos Árabes Unidos. La compañía prevé cotizar su división de IA en el Nasdaq en un "
                "plazo de dieciocho meses. Su modelo de lenguaje YandexGPT ha suscrito acuerdos de colaboración "
                "con universidades en Singapur y Alemania. Algunos analistas cuestionaron si la separación es "
                "verdaderamente completa dada la infraestructura de datos compartida."
            ),
            "date": "2026-05-10",
            "feed_ids": [101],
            "lang": "es",
        },
        {
            "title": "Trump y Putin celebran nueva llamada telefónica sobre Ucrania",
            "text": (
                "El presidente estadounidense Donald Trump habló por teléfono con el presidente ruso Vladímir Putin "
                "durante aproximadamente 90 minutos, según un comunicado de la Casa Blanca. La conversación "
                "abordó Ucrania, el control de armamentos y las relaciones económicas bilaterales. Trump describió "
                "el intercambio como 'muy productivo'. La primera ministra estonia Kaja Kallas y el presidente "
                "francés Emmanuel Macron expresaron su preocupación por la falta de consultas previas con los "
                "aliados de la OTAN. No se publicó ninguna declaración conjunta."
            ),
            "date": "2026-04-18",
            "feed_ids": [102],
            "lang": "es",
        },
        {
            "title": "La OPEP+ prorroga los recortes de producción hasta el tercer trimestre",
            "text": (
                "Los miembros de la OPEP+ acordaron en una reunión ministerial virtual presidida por el "
                "viceprimer ministro ruso Alexandr Nóvak mantener los recortes de producción vigentes hasta "
                "finales del tercer trimestre de 2026. El Brent subió un 2,1 % para superar los 82 dólares "
                "por barril. Arabia Saudí insistió en el cumplimiento estricto de las cuotas. Los analistas "
                "señalaron que la decisión refleja el temor a una desaceleración de la demanda industrial china "
                "y el aumento de la oferta no-OPEP de Estados Unidos y Guyana."
            ),
            "date": "2026-05-07",
            "feed_ids": [101, 102],
            "lang": "es",
        },
        {
            "title": "El G7 acuerda un nuevo paquete de sanciones contra Rusia",
            "text": (
                "Los ministros de Finanzas del G7 alcanzaron un acuerdo sobre un nuevo paquete de sanciones "
                "dirigido a instituciones financieras rusas e intermediarios de terceros países que facilitan "
                "la evasión de sanciones. Las medidas, anunciadas tras una cumbre de dos días en Stresa presidida "
                "por el canciller alemán Friedrich Merz, incluyen amenazas de sanciones secundarias a bancos "
                "de jurisdicciones que procesan importantes volúmenes de transacciones rusas restringidas. "
                "El ministro de Finanzas ruso, Antón Siluánov, calificó el anuncio de 'agresión económica'."
            ),
            "date": "2026-05-15",
            "feed_ids": [102],
            "lang": "es",
        },
        {
            "title": "Rosatom firma contrato para central nuclear en Asia Central",
            "text": (
                "Rosatom ha firmado un contrato de construcción para una central nuclear de 2,4 GW con un Estado "
                "de Asia Central, el séptimo proyecto internacional de la empresa actualmente en desarrollo. "
                "El director general de Rosatom, Alexéi Lijachev, afirmó que la planta reducirá la dependencia "
                "del país del carbón y el gas natural. El Organismo Internacional de Energía Atómica ha sido "
                "informado del acuerdo y realizará una revisión previa de seguridad. EDF y Westinghouse también "
                "habían presentado ofertas. La entrada en operación comercial está prevista para 2034."
            ),
            "date": "2026-04-23",
            "feed_ids": [101, 102],
            "lang": "es",
        },
        {
            "title": "Lavrov se reúne con sus homólogos indio y chino en conferencia de seguridad",
            "text": (
                "El ministro de Exteriores ruso, Serguéi Lavrov, celebró reuniones bilaterales con sus "
                "homólogos indio y chino al margen de una conferencia de seguridad asiática. Los diálogos "
                "con India se centraron en ampliar el comercio bilateral en monedas locales y resolver "
                "pagos pendientes por compras de petróleo ruso. Con su homólogo chino, Lavrov abordó la "
                "coordinación en el Consejo de Seguridad de la ONU y la posible ampliación de la Organización "
                "de Cooperación de Shanghái. El primer ministro Narendra Modi no asistió pero envió un mensaje "
                "que Lavrov describió como 'cálido y constructivo'."
            ),
            "date": "2026-05-20",
            "feed_ids": [102],
            "lang": "es",
        },
    ],
    "pt": [
        {
            "title": "Sberbank registra lucro recorde no primeiro trimestre de 2026",
            "text": (
                "O Sberbank, maior banco da Rússia, divulgou lucro líquido recorde no primeiro trimestre de 2026, "
                "desafiando as expectativas apesar das sanções ocidentais persistentes. O diretor-executivo "
                "Herman Gref atribuiu os resultados à transformação digital acelerada e à expansão para os "
                "mercados asiáticos. O banco processou mais de 12 trilhões de rublos em transações no período, "
                "com crescimento de 18% no crédito ao varejo em relação ao ano anterior. Os sistemas de gestão "
                "de riscos baseados em inteligência artificial reduziram significativamente a taxa de créditos "
                "inadimplentes. Gref anunciou a abertura de escritórios de representação em Pequim e Dubai até "
                "o final de 2026. As ações subiram 3,4% na Bolsa de Moscou."
            ),
            "date": "2026-04-09",
            "feed_ids": [101],
            "lang": "pt",
        },
        {
            "title": "Gazprom e CNPC ampliam fornecimento de gás à China",
            "text": (
                "O diretor-geral do Gazprom, Alexei Miller, assinou em Pequim um acordo-quadro ampliado com a "
                "China National Petroleum Corporation (CNPC) comprometendo-se a fornecer dez bilhões de metros "
                "cúbicos adicionais por ano através da rede Power of Siberia até 2028. Miller classificou o "
                "acordo como 'pedra angular da segurança energética eurasiática'. Grupos ambientais levantaram "
                "preocupações com a expansão das zonas de extração na Sibéria e possíveis emissões de metano. "
                "O acordo inclui ainda um estudo de viabilidade para um segundo gasoduto entre a Sibéria Ocidental "
                "e o nordeste da China."
            ),
            "date": "2026-04-15",
            "feed_ids": [101, 102],
            "lang": "pt",
        },
        {
            "title": "Banco Central da Rússia mantém taxa de juros em 21%",
            "text": (
                "O Banco Central da Rússia manteve sua taxa básica de juros em 21% após reunião em abril. A "
                "governadora Elvira Nabiullina adotou postura cautelosa diante dos primeiros sinais de "
                "moderação da inflação. Os preços ao consumidor subiram 9,1% em relação ao ano anterior em "
                "março, ante 9,7% em fevereiro. Nabiullina reconheceu que o processo desinflacionário permanece "
                "frágil e que as incertezas geopolíticas complicam a transmissão da política monetária. A "
                "projeção de crescimento do PIB para 2026 foi revisada para cima, para 1,8%. A maioria dos "
                "analistas não espera o primeiro corte de juros antes de setembro."
            ),
            "date": "2026-04-26",
            "feed_ids": [101],
            "lang": "pt",
        },
        {
            "title": "Rosneft negocia exploração do Ártico com parceiro indiano",
            "text": (
                "O presidente da Rosneft, Igor Sechin, confirmou que a empresa está em negociações avançadas com "
                "a indiana ONGC Videsh para desenvolver conjuntamente dois blocos de licença no Mar de Kara. "
                "Sechin declarou em fórum de energia em Moscou que a parceria permitiria à Rússia aproveitar "
                "capital e expertise técnica indiana mantendo o controle operacional. As reservas estimadas "
                "nos blocos chegam a quatro bilhões de barris equivalentes de petróleo. As avaliações de "
                "impacto ambiental ainda não foram concluídas. Sechin rejeitou as críticas ocidentais como "
                "politicamente motivadas."
            ),
            "date": "2026-05-03",
            "feed_ids": [101, 102],
            "lang": "pt",
        },
        {
            "title": "Yandex conclui reestruturação e planeja abertura de capital nos EUA",
            "text": (
                "A Yandex concluiu sua reestruturação corporativa, separando as operações do mercado russo de "
                "suas unidades internacionais de inteligência artificial e nuvem, sediadas nos Países Baixos "
                "e nos Emirados Árabes Unidos. A empresa planeja listar sua divisão de IA na Nasdaq em até "
                "dezoito meses. Seu modelo de linguagem YandexGPT firmou parcerias com universidades em "
                "Singapura e na Alemanha. Críticos questionaram se a separação seria de fato completa, dada "
                "a infraestrutura de dados compartilhada."
            ),
            "date": "2026-05-10",
            "feed_ids": [101],
            "lang": "pt",
        },
        {
            "title": "Trump e Putin realizam segunda ligação telefônica em dois meses",
            "text": (
                "O presidente dos EUA, Donald Trump, falou por telefone com o presidente russo Vladimir Putin "
                "por aproximadamente 90 minutos, segundo nota da Casa Branca. A conversa abordou a Ucrânia, "
                "o controle de armamentos e as relações econômicas bilaterais. Trump descreveu a troca como "
                "'muito produtiva'. A primeira-ministra da Estônia, Kaja Kallas, e o presidente francês "
                "Emmanuel Macron manifestaram preocupação com negociações conduzidas sem consulta adequada "
                "aos aliados da OTAN. Nenhum comunicado conjunto foi divulgado."
            ),
            "date": "2026-04-18",
            "feed_ids": [102],
            "lang": "pt",
        },
        {
            "title": "OPEP+ mantém cortes de produção até o terceiro trimestre",
            "text": (
                "Os membros da OPEP+ concordaram em manter os cortes de produção vigentes até o fim do terceiro "
                "trimestre de 2026, em reunião ministerial virtual presidida pelo vice-primeiro-ministro russo "
                "Alexander Novak. O Brent saltou 2,1% para superar US$ 82 por barril. A Arábia Saudita "
                "insistiu na conformidade plena às cotas, após vários membros terem superado suas respectivas "
                "alocações recentemente. Analistas indicaram que a decisão reflete preocupações com a "
                "desaceleração da demanda industrial chinesa e a expansão da oferta não-OPEP nos EUA e na Guiana."
            ),
            "date": "2026-05-07",
            "feed_ids": [101, 102],
            "lang": "pt",
        },
        {
            "title": "G7 acorda novo pacote de sanções contra a Rússia",
            "text": (
                "Os ministros das Finanças do G7 chegaram a um acordo sobre novo pacote de sanções contra "
                "instituições financeiras russas e intermediários de países terceiros que facilitam a evasão "
                "de sanções. As medidas, anunciadas após cúpula de dois dias em Stresa presidida pelo chanceler "
                "alemão Friedrich Merz, incluem ameaças de sanções secundárias a bancos em jurisdições que "
                "processam volumes significativos de transações russas restritas. O ministro russo das Finanças, "
                "Anton Siluanov, classificou o anúncio como 'agressão econômica'."
            ),
            "date": "2026-05-15",
            "feed_ids": [102],
            "lang": "pt",
        },
        {
            "title": "Rosatom assina contrato para usina nuclear na Ásia Central",
            "text": (
                "A Rosatom assinou contrato de construção para usina nuclear de 2,4 GW com um Estado da Ásia "
                "Central, o sétimo projeto internacional da empresa atualmente em desenvolvimento. O "
                "diretor-geral da Rosatom, Alexei Likhachev, afirmou que a planta reduzirá a dependência do "
                "país em carvão e gás natural. A Agência Internacional de Energia Atômica foi notificada do "
                "contrato e conduzirá uma revisão prévia de segurança. EDF e Westinghouse também haviam "
                "apresentado propostas. A operação comercial está prevista para 2034."
            ),
            "date": "2026-04-23",
            "feed_ids": [101, 102],
            "lang": "pt",
        },
        {
            "title": "Lavrov se reúne com homólogos indiano e chinês em conferência de segurança",
            "text": (
                "O ministro das Relações Exteriores russo, Sergei Lavrov, realizou reuniões separadas com seus "
                "homólogos indiano e chinês à margem de conferência de segurança asiática. As conversas com "
                "a Índia focaram na ampliação do comércio bilateral em moedas locais e na resolução de "
                "pagamentos pendentes relacionados a compras de petróleo russo. Com o chanceler chinês, Lavrov "
                "debateu coordenação no Conselho de Segurança da ONU e possível ampliação da Organização de "
                "Cooperação de Xangai. O premier Narendra Modi não compareceu, mas enviou mensagem descrita "
                "por Lavrov como 'calorosa e construtiva'."
            ),
            "date": "2026-05-20",
            "feed_ids": [102],
            "lang": "pt",
        },
    ],
    "it": [
        {
            "title": "Sberbank registra profitti record nel primo trimestre del 2026",
            "text": (
                "Sberbank, il più grande istituto di credito russo, ha annunciato un utile netto record per il "
                "primo trimestre del 2026, sfidando le aspettative nonostante le sanzioni occidentali prolungate. "
                "L'amministratore delegato Herman Gref ha attribuito i risultati alla trasformazione digitale "
                "accelerata e all'espansione nei mercati asiatici. La banca ha elaborato oltre 12 trilioni di "
                "rubli in transazioni nel periodo, con una crescita del credito al dettaglio del 18% su base "
                "annua. I sistemi di gestione del rischio basati sull'intelligenza artificiale hanno ridotto "
                "significativamente il tasso di crediti deteriorati. Gref ha annunciato l'apertura di "
                "rappresentanze a Pechino e Dubai entro la fine del 2026. Il titolo è salito del 3,4% "
                "alla Borsa di Mosca."
            ),
            "date": "2026-04-09",
            "feed_ids": [101],
            "lang": "it",
        },
        {
            "title": "Gazprom e CNPC ampliano le forniture di gas verso la Cina",
            "text": (
                "Il direttore generale di Gazprom, Alexei Miller, ha firmato a Pechino un accordo quadro ampliato "
                "con la China National Petroleum Corporation (CNPC) che prevede la fornitura di ulteriori dieci "
                "miliardi di metri cubi annui attraverso la rete Power of Siberia entro il 2028. Miller ha "
                "definito l'accordo 'pietra angolare della sicurezza energetica eurasiatica'. Le associazioni "
                "ambientaliste hanno sollevato preoccupazioni sull'espansione delle aree di estrazione in "
                "Siberia e sui potenziali rischi di fughe di metano. L'intesa include anche uno studio di "
                "fattibilità per un secondo gasdotto che colleghi la Siberia occidentale alla Cina nordorientale."
            ),
            "date": "2026-04-15",
            "feed_ids": [101, 102],
            "lang": "it",
        },
        {
            "title": "La Banca di Russia mantiene il tasso al 21% con l'inflazione in calo",
            "text": (
                "La Banca di Russia ha mantenuto invariato il tasso di riferimento al 21% dopo la riunione "
                "di aprile. La governatrice Elvira Nabiullina ha assunto un atteggiamento cauto in seguito ai "
                "primi segnali di moderazione dell'inflazione. I prezzi al consumo sono aumentati del 9,1% su "
                "base annua a marzo, rispetto al 9,7% di febbraio. Nabiullina ha riconosciuto che il processo "
                "di disinflazione resta fragile e che le incertezze geopolitiche continuano a complicare il "
                "meccanismo di trasmissione della politica monetaria. La previsione di crescita del PIL per il "
                "2026 è stata rivista al rialzo all'1,8%. Il primo taglio dei tassi non è atteso prima di settembre."
            ),
            "date": "2026-04-26",
            "feed_ids": [101],
            "lang": "it",
        },
        {
            "title": "Rosneft negozia con ONGC lo sviluppo dell'Artico",
            "text": (
                "L'amministratore delegato di Rosneft, Igor Sechin, ha confermato che la società è in trattative "
                "avanzate con la indiana ONGC Videsh per sviluppare congiuntamente due blocchi di licenza nel "
                "Mare di Kara. Sechin ha dichiarato durante un forum energetico a Mosca che la partnership "
                "permetterebbe alla Russia di sfruttare capitali e know-how tecnico indiani mantenendo il "
                "controllo operativo. Le riserve stimate nei blocchi del Mare di Kara ammontano a fino a "
                "quattro miliardi di barili equivalenti di petrolio. Le valutazioni di impatto ambientale "
                "non sono ancora state completate. Sechin ha respinto le critiche occidentali come motivate "
                "politicamente."
            ),
            "date": "2026-05-03",
            "feed_ids": [101, 102],
            "lang": "it",
        },
        {
            "title": "Yandex completa la ristrutturazione e pianifica quotazione a Wall Street",
            "text": (
                "Yandex ha completato la ristrutturazione societaria, separando le operazioni del mercato "
                "russo dalle divisioni internazionali di intelligenza artificiale e cloud, con sede nei "
                "Paesi Bassi e negli Emirati Arabi Uniti. La società prevede di quotare la divisione IA "
                "al Nasdaq entro diciotto mesi. Il suo modello linguistico YandexGPT ha stretto partnership "
                "con università a Singapore e in Germania. I critici hanno messo in dubbio se la separazione "
                "fosse davvero completa, considerata la condivisione dell'infrastruttura dati."
            ),
            "date": "2026-05-10",
            "feed_ids": [101],
            "lang": "it",
        },
        {
            "title": "Trump e Putin si sentono per la seconda volta in due mesi",
            "text": (
                "Il presidente statunitense Donald Trump ha parlato per telefono con il presidente russo "
                "Vladimir Putin per circa 90 minuti, secondo una nota della Casa Bianca. La conversazione "
                "ha riguardato l'Ucraina, il controllo degli armamenti e le relazioni economiche bilaterali. "
                "Trump ha descritto lo scambio come 'molto produttivo'. La premier estone Kaja Kallas e il "
                "presidente francese Emmanuel Macron hanno espresso preoccupazione per le trattative condotte "
                "senza adeguata consultazione con i partner della NATO. Non è stato rilasciato alcun "
                "comunicato congiunto."
            ),
            "date": "2026-04-18",
            "feed_ids": [102],
            "lang": "it",
        },
        {
            "title": "L'OPEC+ mantiene i tagli alla produzione fino al terzo trimestre",
            "text": (
                "I membri dell'OPEC+ hanno concordato di mantenere i tagli alla produzione in vigore fino "
                "alla fine del terzo trimestre del 2026, dopo una riunione ministeriale virtuale presieduta "
                "dal vice primo ministro russo Alexander Novak. Il Brent è salito del 2,1%, superando gli "
                "82 dollari al barile. L'Arabia Saudita ha insistito sul pieno rispetto delle quote da parte "
                "dei membri. Gli analisti hanno indicato che la decisione riflette i timori legati a una "
                "domanda industriale cinese in rallentamento e all'aumento dell'offerta non-OPEC proveniente "
                "da Stati Uniti e Guyana."
            ),
            "date": "2026-05-07",
            "feed_ids": [101, 102],
            "lang": "it",
        },
        {
            "title": "Il G7 approva un nuovo pacchetto di sanzioni contro la Russia",
            "text": (
                "I ministri delle Finanze del G7 hanno raggiunto un accordo su un nuovo pacchetto di sanzioni "
                "contro le istituzioni finanziarie russe e gli intermediari di paesi terzi che facilitano "
                "l'elusione delle sanzioni. Le misure, annunciate dopo un vertice di due giorni a Stresa "
                "presieduto dal cancelliere tedesco Friedrich Merz, comprendono minacce di sanzioni secondarie "
                "contro le banche di giurisdizioni che elaborano ingenti volumi di transazioni russe vietate. "
                "Trentaquattro persone fisiche e diciotto entità sono state aggiunte alle liste. Il ministro "
                "delle Finanze russo Anton Siluanov ha definito l'annuncio 'aggressione economica'."
            ),
            "date": "2026-05-15",
            "feed_ids": [102],
            "lang": "it",
        },
        {
            "title": "Rosatom firma un contratto per una centrale nucleare in Asia centrale",
            "text": (
                "Rosatom ha firmato un contratto di costruzione per una centrale nucleare da 2,4 GW con uno "
                "Stato dell'Asia centrale, il settimo progetto internazionale dell'azienda attualmente in "
                "sviluppo. Il direttore generale di Rosatom, Alexei Likhachev, ha dichiarato che l'impianto "
                "ridurrà la dipendenza del paese dal carbone e dal gas naturale. L'Agenzia internazionale "
                "per l'energia atomica è stata notificata dell'accordo e condurrà una revisione preventiva "
                "della sicurezza. Anche EDF e Westinghouse avevano presentato offerte. L'avvio dell'esercizio "
                "commerciale è previsto per il 2034."
            ),
            "date": "2026-04-23",
            "feed_ids": [101, 102],
            "lang": "it",
        },
        {
            "title": "Lavrov incontra i colleghi indiano e cinese a margine di una conferenza sulla sicurezza",
            "text": (
                "Il ministro degli Esteri russo Sergei Lavrov ha tenuto incontri separati con i suoi omologhi "
                "indiano e cinese a margine di una conferenza sulla sicurezza asiatica. I colloqui con "
                "l'India si sono concentrati sull'espansione degli scambi bilaterali in valute locali e "
                "sulla risoluzione di pagamenti in sospeso relativi agli acquisti di petrolio russo. Con "
                "l'omologo cinese, Lavrov ha discusso il coordinamento in seno al Consiglio di sicurezza "
                "dell'ONU e la possibile estensione dell'agenda dell'Organizzazione per la cooperazione "
                "di Shanghai. Il primo ministro Narendra Modi non era presente ma ha inviato un messaggio "
                "che Lavrov ha descritto come 'caloroso e costruttivo'."
            ),
            "date": "2026-05-20",
            "feed_ids": [102],
            "lang": "it",
        },
    ],
    "nl": [
        {
            "title": "Sberbank boekt recordwinst ondanks westerse sancties",
            "text": (
                "Sberbank, Ruslands grootste bank, heeft een recordnettowinst bekendgemaakt voor het eerste "
                "kwartaal van 2026, waarmee de bank de verwachtingen overtrof ondanks aanhoudende westerse "
                "sancties. Directeur Herman Gref schreef de resultaten toe aan versnelde digitalisering en "
                "uitbreiding naar Aziatische markten. De bank verwerkte meer dan 12 biljoen roebel aan "
                "transacties in de verslagperiode, met een groei van 18% in de particuliere kredietverlening "
                "op jaarbasis. AI-gestuurde risicobeheerssystemen verlaagden de verhouding aan slechte "
                "leningen aanzienlijk. Gref kondigde de opening van vertegenwoordigingen in Peking en Dubai "
                "vóór eind 2026 aan. Het aandeel steeg 3,4% aan de Moskouse beurs na de aankondiging."
            ),
            "date": "2026-04-09",
            "feed_ids": [101],
            "lang": "nl",
        },
        {
            "title": "Gazprom en CNPC breiden gaslevering aan China verder uit",
            "text": (
                "Gazprom-directeur Alexei Miller ondertekende in Peking een uitgebreid raamakkoord met de "
                "China National Petroleum Corporation (CNPC), waarbij hij zich verbond tot de levering van "
                "tien miljard kubieke meter extra per jaar via het Power of Siberia-netwerk voor 2028. Miller "
                "noemde het akkoord 'een hoeksteen van de Euraziatische energiezekerheid'. Milieugroepen "
                "uitten bezorgdheid over de uitbreiding van Siberische wingebieden en mogelijke "
                "methaanlekkages. De overeenkomst omvat ook een haalbaarheidsstudie voor een tweede "
                "hoofdpijpleiding van West-Siberië naar Noordoost-China."
            ),
            "date": "2026-04-15",
            "feed_ids": [101, 102],
            "lang": "nl",
        },
        {
            "title": "Bank of Russia handhaaft rente op 21% nu inflatie afneemt",
            "text": (
                "De Bank of Russia handhaafde haar beleidsrente op 21% na de aprilbijeenkomst. Gouverneur "
                "Elvira Nabiullina nam een voorzichtige houding aan nu de inflatie eerste tekenen van "
                "matiging vertoont. De consumentenprijzen stegen in maart met 9,1% op jaarbasis, na 9,7% "
                "in februari. Nabiullina erkende dat het desinflatieproces kwetsbaar blijft en dat "
                "geopolitieke onzekerheden het monetairbeleidstransmissiemechanisme bemoeilijken. De "
                "bbp-groeiprognose voor 2026 werd opwaarts bijgesteld naar 1,8%. Analisten verwachten "
                "de eerste renteverlaging niet eerder dan september."
            ),
            "date": "2026-04-26",
            "feed_ids": [101],
            "lang": "nl",
        },
        {
            "title": "Rosneft onderhandelt met ONGC over Arctische exploratie",
            "text": (
                "Rosneft-directeur Igor Sechin bevestigde dat het bedrijf in gevorderd overleg is met het "
                "Indiase ONGC Videsh over een gezamenlijk ontwikkelingsprogramma voor twee licentiepercelen "
                "in de Karazee. Sechin zei op een energie-forum in Moskou dat het partnerschap Rusland "
                "in staat stelt Indisch kapitaal en technische expertise te benutten terwijl het operationele "
                "controle behoudt. De geraamde reserves in de Karazee-percelen bedragen tot vier miljard "
                "vaten olie-equivalent. Milieu-effectenbeoordelingen zijn nog niet afgerond. Sechin wees "
                "westerse kritiek af als politiek gemotiveerd."
            ),
            "date": "2026-05-03",
            "feed_ids": [101, 102],
            "lang": "nl",
        },
        {
            "title": "Yandex rondt herstructurering af en plant beursnotering in de VS",
            "text": (
                "Yandex heeft zijn herstructurering afgerond en de Russische activiteiten gescheiden van de "
                "internationale AI- en clouddivisies, met hoofdkantoor in Nederland en de VAE. Het bedrijf "
                "wil zijn AI-divisie binnen achttien maanden op de Nasdaq noteren. Zijn taalmodel YandexGPT "
                "heeft samenwerkingsverbanden aangegaan met universiteiten in Singapore en Duitsland. Critici "
                "betwijfelden of een volledige scheiding haalbaar is gezien de gedeelde data-infrastructuur."
            ),
            "date": "2026-05-10",
            "feed_ids": [101],
            "lang": "nl",
        },
        {
            "title": "Trump en Poetin houden tweede telefoongesprek in twee maanden",
            "text": (
                "De Amerikaanse president Donald Trump sprak telefonisch met de Russische president Vladimir "
                "Poetin gedurende ongeveer 90 minuten, aldus een korte verklaring van het Witte Huis. Het "
                "gesprek betrof Oekraïne, wapenbeheersing en bilaterale economische betrekkingen. Trump "
                "omschreef het als 'zeer productief'. De Estse premier Kaja Kallas en de Franse president "
                "Emmanuel Macron uitten bezorgdheid dat onderhandelingen plaatsvinden zonder adequate "
                "afstemming met NAVO-partners. Er werd geen gezamenlijke verklaring uitgebracht."
            ),
            "date": "2026-04-18",
            "feed_ids": [102],
            "lang": "nl",
        },
        {
            "title": "OPEC+ handhaaft productiebeperkingen tot derde kwartaal",
            "text": (
                "De OPEC+-leden kwamen overeen de bestaande productiebeperkingen te handhaven tot het einde "
                "van het derde kwartaal van 2026, tijdens een virtuele ministeriële bijeenkomst onder "
                "voorzitterschap van de Russische vicepremier Alexander Novak. De Brent-olieprijs steeg "
                "2,1% naar boven de $82 per vat. Saudi-Arabië drong aan op volledige naleving van de "
                "quota. Analisten stelden dat het besluit de zorgen weerspiegelt over een vertragende "
                "Chinese industriële vraag en een toenemend niet-OPEC-aanbod uit de VS en Guyana."
            ),
            "date": "2026-05-07",
            "feed_ids": [101, 102],
            "lang": "nl",
        },
        {
            "title": "G7 stemt in met nieuw sanctiepakket gericht op Rusland",
            "text": (
                "De G7-ministers van Financiën bereikten overeenstemming over een nieuw sanctiepakket "
                "gericht op Russische financiële instellingen en intermediairs in derde landen die "
                "sanctie-ontwijking faciliteren. De maatregelen, aangekondigd na een tweedaagse top in "
                "Stresa onder voorzitterschap van de Duitse bondskanselier Friedrich Merz, omvatten "
                "secundaire sanctiedreigingen aan banken in rechtsgebieden die aanzienlijke volumes "
                "beperkte Russische transacties verwerken. Vierendertig personen en achttien entiteiten "
                "werden nieuw op de lijst geplaatst. De Russische minister van Financiën Anton Siluanov "
                "noemde de aankondiging 'economische agressie'."
            ),
            "date": "2026-05-15",
            "feed_ids": [102],
            "lang": "nl",
        },
        {
            "title": "Rosatom ondertekent contract voor kerncentrale in Centraal-Azië",
            "text": (
                "Rosatom heeft een bouwcontract ondertekend voor een kerncentrale van 2,4 GW met een "
                "Centraal-Aziatische staat, het zevende internationale project van het bedrijf in "
                "ontwikkeling. Rosatom-directeur-generaal Alexei Likhachev zei dat de centrale de "
                "afhankelijkheid van het land van kolen en aardgas zal verminderen. Het Internationaal "
                "Atoomagentschap werd op de hoogte gesteld van de overeenkomst en zal een veiligheidsbeoordeling "
                "uitvoeren. EDF en Westinghouse hadden ook offertes ingediend. De commerciële ingebruikname "
                "is gepland voor 2034."
            ),
            "date": "2026-04-23",
            "feed_ids": [101, 102],
            "lang": "nl",
        },
        {
            "title": "Lavrov ontmoet Indiase en Chinese collega's op veiligheidsconferentie",
            "text": (
                "De Russische minister van Buitenlandse Zaken Sergei Lavrov hield afzonderlijke gesprekken "
                "met zijn Indiase en Chinese collega's aan de zijlijn van een Aziatische veiligheidsconferentie. "
                "De besprekingen met India concentreerden zich op het uitbreiden van bilaterale handel in "
                "lokale valuta's en het oplossen van openstaande betalingen in verband met Russische "
                "olie-aankopen. Met zijn Chinese collega besprak Lavrov coördinatie in de VN-Veiligheidsraad "
                "en een mogelijke verbreding van de agenda van de Shanghai Cooperation Organisation. "
                "Premier Narendra Modi was er niet bij, maar stuurde een bericht dat Lavrov omschreef als "
                "'warm en constructief'."
            ),
            "date": "2026-05-20",
            "feed_ids": [102],
            "lang": "nl",
        },
    ],
}


def build_doc(doc_id: int, lang: str, article: dict) -> dict:
    pub_date = f"{article['date']}T09:00:00"
    return {
        "id": doc_id,
        "uuid": str(uuid.uuid4()),
        "title": article["title"],
        "text": article["text"],
        "preview": article["text"][:200],
        "publication_date_datetime": pub_date,
        "publication_author": None,
        "language_id": lang,
        "feed_ids": article["feed_ids"],
        "is_processed": False,
    }


def main():
    data = json.loads(DOCS_PATH.read_text(encoding="utf-8"))

    next_id = 1099
    lang_order = ["en", "de", "fr", "es", "pt", "it", "nl"]
    new_docs = []
    for lang in lang_order:
        for article in ARTICLES[lang]:
            new_docs.append(build_doc(next_id, lang, article))
            next_id += 1

    data.extend(new_docs)
    DOCS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Added {len(new_docs)} documents. IDs {1099}–{next_id - 1}. Total: {len(data)}.")


if __name__ == "__main__":
    main()
