"""Texts to read aloud, so that SautiNexa can count its own mistakes.

They have no numbers and no words with two spellings, because "16" for "sixteen" is not a mistake.
The passages are named in full, the way a preacher would.
"""

from dataclasses import dataclass

from app.scripture.parser import Reference


@dataclass(frozen=True)
class Reading:
    code: str
    title: str
    language: str | None  # empty when it uses both
    text: str
    passages: tuple[Reference, ...] = ()  # when given, passages are counted instead of words


ENGLISH = Reading(
    "english",
    "English",
    "en",
    "Good morning, church. It is good to see all of you today. Please greet the person sitting "
    "next to you and tell them that they are welcome. This week I was walking through the market "
    "when an old friend called my name. She told me that her family had been praying for rain, "
    "and that the rain had finally come. We stood there and thanked God together. Sometimes we "
    "forget how patient he is with us. We ask in the morning and we complain in the evening. But "
    "faith is like a seed in the ground. You do not see it growing, yet it is growing. So let us "
    "not grow tired of doing good. Let us serve people with joy, forgive quickly, and keep our "
    "promises.",
)
KISWAHILI = Reading(
    "kiswahili",
    "Kiswahili",
    "sw",
    "Bwana asifiwe kanisa. Nina furaha kubwa kuwaona nyote siku ya leo. Tafadhali msalimie "
    "jirani yako na umwambie karibu sana. Wiki hii nilikuwa nikitembea sokoni na rafiki yangu wa "
    "zamani akaniita kwa jina. Aliniambia kwamba familia yake ilikuwa ikiomba mvua, na sasa mvua "
    "imenyesha. Tulisimama pale tukamshukuru Mungu pamoja. Wakati mwingine tunasahau jinsi Mungu "
    "alivyo mvumilivu kwetu. Tunaomba asubuhi, na jioni tunalalamika. Lakini imani ni kama mbegu "
    "iliyo ardhini. Huioni ikikua, lakini inakua. Kwa hiyo tusichoke kutenda mema. Tuwatumikie "
    "watu kwa furaha, tusamehe haraka, na tutimize ahadi zetu.",
)
PASSAGES = Reading(
    "passages",
    "Bible passages",
    None,
    "Please open your Bibles to John chapter three, verse sixteen.\n"
    "Let us read Romans chapter eight, verses twenty-eight to thirty.\n"
    "David tells us in Psalm twenty-three, verse one.\n"
    "Turn with me to First Corinthians chapter thirteen, verse four.\n"
    "Paul writes in Philippians chapter four, verse thirteen.\n"
    "Tufungue Biblia zetu katika Mathayo sura ya tano, mstari wa tatu.\n"
    "Tusome Isaya sura ya arobaini, mstari wa thelathini na moja.\n"
    "Neno la Mungu linasema katika Waebrania sura ya kumi na moja, mstari wa kwanza.\n"
    "Twende kwenye Yakobo sura ya kwanza, mstari wa tano.\n"
    "Tumalizie na Ufunuo sura ya tatu, mstari wa ishirini.",
    (
        Reference(43, 3, 16),
        Reference(45, 8, 28, 30),
        Reference(19, 23, 1),
        Reference(46, 13, 4),
        Reference(50, 4, 13),
        Reference(40, 5, 3),
        Reference(23, 40, 31),
        Reference(58, 11, 1),
        Reference(59, 1, 5),
        Reference(66, 3, 20),
    ),
)
READINGS = {reading.code: reading for reading in (ENGLISH, KISWAHILI, PASSAGES)}
