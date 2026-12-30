"""Each shipped article gets its own text, in English and Tamil. Before, the page showed the same paragraphs under every title.

An article changed by the temple stays. The first one is no longer called the sthala puranam: it does not tell this temple's history.
"""
from django.db import migrations

SHIPPED_TITLES = {
    "sthala-puranam": "Sthala Puranam of Sri Navapasana Raja Murugan Temple",
    "why-pradosham": "Why Pradosham is the Most Powerful Time for Shiva Worship",
    "annadhanam": "Annam Param Brahmam – The Merit of Annadhanam",
    "kubera-worship": "How to Worship Lord Kubera at Home",
}
TEXTS = {
    "sthala-puranam": {
        "title": "Navapashanam and the Siddhar Tradition",
        "ta": "நவபாஷாணமும் சித்தர் மரபும்",
        "pooja": "sashti-abhishekam",
        "excerpt": "What Navapashanam is, how it is linked to Siddhar Bhogar and Palani, and how Lord Murugan is worshipped in this tradition.",
        "excerpt_ta": "நவபாஷாணம் என்றால் என்ன, சித்தர் போகருக்கும் பழனிக்கும் உள்ள தொடர்பு, இந்த மரபில் முருகனை வழிபடும் முறை.",
        "body": """## Nine substances in one form
Nava means nine, and pashanam is the name of certain strong mineral substances. In the Siddha tradition of the Tamil land, Navapashanam is the binding of nine such substances into one solid form. How it was done was handed down only from teacher to disciple.

## Bhogar and Palani
Tradition says that the Siddhar Bhogar made the image of Lord Dhandayuthapani on the hill of Palani from Navapashanam. His samadhi shrine is inside the Palani temple. Devotees hold the abhishekam of a Navapashana image to be specially sacred, and receive its prasadam with reverence.

## Who the Siddhars were
The Siddhars were seekers who joined devotion, yoga and medicine. Tamil tradition counts eighteen of them. Many of them sang of Lord Murugan, who is also honoured as the teacher of the sage Agathiyar.

## Worship at this peedam
Sri Navapasana Raja Murugan Temple is a Siddhar Peedam on Murugan Kovil Street, North Poonamallee, Chennai. Sashti and Kiruthigai are the days most dear to Lord Murugan. On these days:
- Come after a bath, and fast if your health allows it.
- Offer milk or flowers for the abhishekam and alangaram.
- Say Om Saravanabhava 108 times.
- Read the Kanda Sashti Kavasam in the evening.""",
        "body_ta": """## ஒன்பது பொருட்கள், ஒரே வடிவம்
நவம் என்றால் ஒன்பது. பாஷாணம் என்பது சில வீரியமான கனிமப் பொருட்களின் பெயர். இப்படிப்பட்ட ஒன்பது பொருட்களை ஒரே திடமான வடிவமாகக் கட்டுவதே சித்தர் மரபில் நவபாஷாணம். இதைச் செய்யும் முறை குருவிடமிருந்து சீடருக்கு மட்டுமே சொல்லித் தரப்பட்டது.

## போகரும் பழனியும்
பழனி மலையில் உள்ள தண்டாயுதபாணி திருமேனியைப் போகர் சித்தர் நவபாஷாணத்தால் உருவாக்கினார் என்பது மரபு. அவருடைய ஜீவசமாதி பழனி கோவிலுக்குள்ளேயே உள்ளது. நவபாஷாணத் திருமேனிக்குச் செய்யும் அபிஷேகத்தைப் பக்தர்கள் மிகவும் புனிதமாகக் கருதி, அதன் பிரசாதத்தைப் பக்தியோடு பெறுகிறார்கள்.

## சித்தர்கள் யார்?
பக்தி, யோகம், மருத்துவம் மூன்றையும் இணைத்து வாழ்ந்தவர்கள் சித்தர்கள். தமிழ் மரபு பதினெட்டுச் சித்தர்களைச் சொல்கிறது. அவர்களில் பலர் முருகனைப் பாடியுள்ளனர். அகத்தியருக்கு உபதேசம் செய்த குருவாகவும் முருகன் போற்றப்படுகிறார்.

## இந்தப் பீடத்தில் வழிபாடு
ஸ்ரீ நவபாஷாண ராஜ முருகன் கோயில், சென்னை வடக்கு பூந்தமல்லி, முருகன் கோவில் தெருவில் உள்ள சித்தர் பீடம். சஷ்டியும் கிருத்திகையும் முருகனுக்கு மிகவும் உகந்த நாட்கள். அந்த நாட்களில்:
- குளித்துவிட்டு வாருங்கள்; உடல்நிலை அனுமதித்தால் விரதம் இருங்கள்.
- அபிஷேகத்துக்குப் பாலும், அலங்காரத்துக்குப் பூவும் கொடுங்கள்.
- ஓம் சரவணபவ 108 முறை சொல்லுங்கள்.
- மாலையில் கந்த சஷ்டி கவசம் படியுங்கள்.""",
    },
    "why-pradosham": {
        "title": "Why We Worship Shiva at Pradosham",
        "ta": "பிரதோஷத்தின் மகிமை",
        "pooja": "pradosham-abhishekam",
        "excerpt": "The churning of the ocean, the dance between the horns of Nandi, and what to do on a Pradosham evening.",
        "excerpt_ta": "பாற்கடல் கடைந்த கதை, நந்தியின் கொம்புகளுக்கு நடுவே ஆடிய நடனம், பிரதோஷ மாலையில் செய்ய வேண்டியவை.",
        "body": """## When it comes
Pradosham is the evening of Thrayodasi, the thirteenth thithi. It comes twice a month, once in the waxing and once in the waning moon. In the temples of Tamil Nadu the worship is usually between 4:30 and 6:00 PM. A Pradosham on a Saturday is called Sani Pradosham and is held to be the greatest.

## The poison and the blue throat
The devas and asuras churned the ocean of milk to gain amrita. The serpent Vasuki was their rope. Before the amrita, a terrible poison called Alahalam came up, and no one could stand near it. They ran to Shiva. He took the poison and drank it to save the worlds. Parvathi held His throat, the poison stayed there, and the throat turned blue. So He is called Neelakantar, the one with the blue throat.

## The dance on Nandi
The story goes on that on the evening of Thrayodasi, Shiva danced in joy between the horns of Nandi, and all the devas came to see it. That is why Nandi receives abhishekam along with Shiva at Pradosham, and why devotees look at the Lord between Nandi's horns.

## What to do on that evening
- Fast during the day if your health allows it, or eat simple food.
- Bring vilvam leaves for Shiva and arugampul grass for Nandi.
- Offer milk, curd, sandal or tender coconut for the abhishekam.
- Say Om Namah Shivaya while the abhishekam is performed.
- Break the fast with prasadam after the deeparadhanai.""",
        "body_ta": """## எப்போது வரும்?
திரயோதசி திதி உள்ள மாலை நேரமே பிரதோஷம். வளர்பிறையில் ஒன்று, தேய்பிறையில் ஒன்று என மாதம் இருமுறை வரும். தமிழகக் கோவில்களில் பொதுவாக மாலை 4:30 முதல் 6:00 வரை வழிபாடு நடக்கும். சனிக்கிழமையில் வரும் பிரதோஷம் சனிப் பிரதோஷம்; இது மிகவும் சிறப்பானது.

## ஆலகால விஷமும் நீலகண்டமும்
அமிர்தம் பெறுவதற்காகத் தேவர்களும் அசுரர்களும் பாற்கடலைக் கடைந்தார்கள். வாசுகிப் பாம்பே கயிறு. அமிர்தத்துக்கு முன்னால் ஆலகாலம் என்ற கொடிய விஷம் வெளிவந்தது. அனைவரும் சிவனிடம் ஓடினார்கள். உலகைக் காக்க அவர் அந்த விஷத்தை அருந்தினார். பார்வதி அவருடைய கழுத்தைப் பிடிக்க, விஷம் அங்கேயே நின்று கழுத்து நீலமானது. அதனால் அவர் நீலகண்டர் ஆனார்.

## நந்தியின் மேல் நடனம்
திரயோதசி மாலையில் நந்தியின் இரு கொம்புகளுக்கு நடுவே சிவன் ஆனந்த நடனம் ஆடினார்; தேவர்கள் அனைவரும் அதைக் காண வந்தார்கள் என்பது ஐதீகம். அதனால்தான் பிரதோஷத்தில் சிவனோடு நந்திக்கும் அபிஷேகம் நடக்கிறது. பக்தர்கள் நந்தியின் கொம்புகளுக்கு நடுவே இறைவனைத் தரிசிக்கிறார்கள்.

## அன்று மாலை என்ன செய்யலாம்?
- உடல்நிலை அனுமதித்தால் பகலில் விரதம் இருங்கள்; இல்லையென்றால் எளிய உணவு சாப்பிடுங்கள்.
- சிவனுக்கு வில்வ இலையும் நந்திக்கு அருகம்புல்லும் கொண்டு வாருங்கள்.
- அபிஷேகத்துக்குப் பால், தயிர், சந்தனம் அல்லது இளநீர் கொடுங்கள்.
- அபிஷேகம் நடக்கும்போது ஓம் நமசிவாய சொல்லுங்கள்.
- தீபாராதனைக்குப் பிறகு பிரசாதம் சாப்பிட்டு விரதத்தை முடியுங்கள்.""",
    },
    "annadhanam": {
        "title": "Annam Param Brahmam: The Merit of Annadhanam",
        "ta": "அன்னம் பரம்பிரம்மம்",
        "pooja": "annadhanam-archana",
        "excerpt": "What the Upanishad, Manimekalai and Vallalar say about giving food, and how to give an annadhanam in your family name.",
        "excerpt_ta": "உணவு கொடுப்பதைப் பற்றி உபநிஷதம், மணிமேகலை, வள்ளலார் சொல்வது என்ன? உங்கள் குடும்பப் பெயரில் அன்னதானம் செய்வது எப்படி?",
        "body": """## Food is Brahman
In the Taittiriya Upanishad the young Bhrigu asks his father what Brahman is. The first thing he understands is this: food is Brahman, because all beings are born from food and live by food. The same Upanishad asks us never to speak ill of food, and to grow plenty of it for all.

## Those who give food give life
The Tamil epic Manimekalai says it in one line: உண்டி கொடுத்தோர் உயிர் கொடுத்தோரே. Those who gave food gave life. Manimekalai receives the bowl Amudhasurabhi, which never becomes empty, and uses it to feed the hungry.

## The kitchen of Vallalar
In 1867 Vallalar (Ramalinga Adigalar) opened the Sathya Dharma Salai at Vadalur to feed everyone who came hungry, whatever their caste or creed. The stove he lit there still serves food today.

## Giving in your family name
Any day is good for annadhanam. These are the days most families choose:
- A birthday or wedding day.
- The birth star of a child or an elder.
- Amavasai or the yearly day of someone who has passed away.
- The day before or after a new beginning, such as a house or a job.
Tell the temple the names and the date. The sankalpam is made in those names, and the food is served to the devotees as prasadam.""",
        "body_ta": """## அன்னமே பிரம்மம்
தைத்திரீய உபநிஷதத்தில், பிரம்மம் என்றால் என்ன என்று பிருகு தன் தந்தையிடம் கேட்கிறார். அவர் முதலில் உணர்வது இதுதான்: அன்னமே பிரம்மம். ஏனென்றால் எல்லா உயிர்களும் உணவால் பிறந்து, உணவால் வாழ்கின்றன. உணவை ஒருபோதும் இகழாதே, எல்லோருக்கும் போதுமான உணவை உருவாக்கு என்றும் அதே உபநிஷதம் சொல்கிறது.

## உண்டி கொடுத்தோர் உயிர் கொடுத்தோரே
மணிமேகலைக் காப்பியம் இதை ஒரே வரியில் சொல்கிறது: உண்டி கொடுத்தோர் உயிர் கொடுத்தோரே. எடுக்க எடுக்கக் குறையாத அமுதசுரபி என்ற பாத்திரம் மணிமேகலைக்குக் கிடைக்கிறது. பசித்தவர்களுக்கு உணவளிக்கவே அவள் அதைப் பயன்படுத்துகிறாள்.

## வள்ளலார் ஏற்றிய அடுப்பு
1867-இல் வள்ளலார் வடலூரில் சத்திய தருமச்சாலையைத் தொடங்கினார். சாதி, மதம் பாராமல் பசியோடு வந்த எல்லோருக்கும் அங்கு உணவு அளிக்கப்பட்டது. அன்று அவர் ஏற்றிய அடுப்பு இன்றும் உணவளித்து வருகிறது.

## உங்கள் குடும்பப் பெயரில் அன்னதானம்
அன்னதானத்துக்கு எல்லா நாளும் நல்ல நாளே. பலர் தேர்ந்தெடுக்கும் நாட்கள்:
- பிறந்தநாள் அல்லது திருமண நாள்.
- குழந்தை அல்லது பெரியவரின் ஜன்ம நட்சத்திரம்.
- அமாவாசை அல்லது மறைந்தவரின் திதி நாள்.
- புது வீடு, புது வேலை போன்ற தொடக்கத்துக்கு முன்போ பின்போ.
பெயர்களையும் தேதியையும் கோவிலில் சொல்லுங்கள். அந்தப் பெயர்களில் சங்கல்பம் செய்து, பக்தர்களுக்கு உணவு பிரசாதமாக வழங்கப்படும்.""",
    },
    "kubera-worship": {
        "title": "How to Worship Lord Kubera at Home",
        "ta": "வீட்டில் குபேர வழிபாடு",
        "pooja": "kubera-lakshmi",
        "excerpt": "Direction, day, lamp, kolam and mantra: a simple Kubera pooja that any family can do.",
        "excerpt_ta": "திசை, நாள், விளக்கு, கோலம், மந்திரம்: எந்தக் குடும்பமும் செய்யக்கூடிய எளிய குபேர பூஜை.",
        "body": """## Who Kubera is
Kubera is the king of the Yakshas, the guardian of the north and the keeper of wealth. He is a great devotee of Shiva. He is worshipped together with Mahalakshmi: she gives wealth, and he looks after it.

## Day and direction
Many families in Tamil Nadu keep Thursday evening from 5 to 8 as Kubera kalam. Friday and Pournami are also good. Place the picture or lamp so that you face north when you pray, for the north is his direction.

## The Kubera kolam
Draw a square of nine boxes with rice flour and write these numbers. Every row, every column and both slanting lines add up to 72.
| 27 20 25
| 22 24 26
| 23 28 21

## The pooja, step by step
1. Clean the place, draw the kolam and light a ghee lamp.
2. Pray to Vinayagar first.
3. Put one coin and a flower on each number, from 20 to 28.
4. Say the Kubera mantra 11 or 108 times. You find it on our Mantras page.
5. Offer milk, fruit or sweet pongal, and show the camphor.
6. Share the prasadam. Keep the coins in the pooja room, and give them to someone in need or to a temple.

## Remember
Kubera worship goes along with honest work and giving. Tradition says that wealth stays where it is shared.""",
        "body_ta": """## குபேரர் யார்?
யக்ஷர்களின் அரசர், வடக்குத் திசையின் காவலர், செல்வத்தைக் காப்பவர் குபேரர். அவர் சிறந்த சிவபக்தர். மகாலட்சுமியோடு சேர்த்து அவரை வழிபடுவது வழக்கம்: செல்வத்தைத் தருபவள் லட்சுமி, அதைக் காப்பவர் குபேரர்.

## நாளும் திசையும்
வியாழக்கிழமை மாலை 5 முதல் 8 வரை குபேர காலம் என்று தமிழகத்தில் பல குடும்பங்கள் கடைப்பிடிக்கின்றன. வெள்ளிக்கிழமையும் பௌர்ணமியும் நல்ல நாட்கள். வடக்கு அவருடைய திசை என்பதால், நீங்கள் வடக்கு நோக்கி வணங்கும்படி படத்தையோ விளக்கையோ வையுங்கள்.

## குபேர கோலம்
அரிசி மாவால் ஒன்பது கட்டங்கள் வரைந்து இந்த எண்களை எழுதுங்கள். எந்த வரிசையைக் கூட்டினாலும், குறுக்காகக் கூட்டினாலும் 72 வரும்.
| 27 20 25
| 22 24 26
| 23 28 21

## பூஜை செய்யும் முறை
1. இடத்தைச் சுத்தம் செய்து, கோலமிட்டு, நெய் விளக்கு ஏற்றுங்கள்.
2. முதலில் விநாயகரை வணங்குங்கள்.
3. 20 முதல் 28 வரை ஒவ்வொரு எண்ணின் மேலும் ஒரு நாணயமும் பூவும் வையுங்கள்.
4. குபேர மந்திரத்தை 11 அல்லது 108 முறை சொல்லுங்கள். அது எங்கள் மந்திரங்கள் பக்கத்தில் உள்ளது.
5. பால், பழம் அல்லது சர்க்கரைப் பொங்கல் படைத்து, கற்பூரம் காட்டுங்கள்.
6. பிரசாதத்தைப் பகிர்ந்து கொள்ளுங்கள். நாணயங்களைப் பூஜை அறையில் வைத்திருந்து, தேவைப்படுபவருக்கோ கோவிலுக்கோ கொடுங்கள்.

## மறக்க வேண்டாம்
நேர்மையான உழைப்பும் தானமும் சேர்ந்ததே குபேர வழிபாடு. பகிரும் இடத்தில்தான் செல்வம் தங்கும் என்பது நம்பிக்கை.""",
    },
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='ARTICLES', slug__in=TEXTS):
        if row.data.get('title') == SHIPPED_TITLES[row.slug] and not row.data.get('body'):
            row.data = {**{k: v for k, v in row.data.items() if k != 'read'}, **TEXTS[row.slug]}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0016_mantras_tamil')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
