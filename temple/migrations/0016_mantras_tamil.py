"""The shipped mantras also in Tamil letters, with English meanings; texts changed by the temple stay.

The sixth verse was named a dhyanam; it is from the Devi Mahatmyam. The lengths (`dur`) belonged to no recording.
"""
from django.db import migrations

TEXTS = {  # shipped name: new and changed fields
    "Shadakshara Mantra (Om Saravanabhava)": {
        "name": "Om Saravanabhava",
        "name_ta": "ஓம் சரவணபவ",
        "deity": "Murugan",
        "deity_ta": "முருகன்",
        "text_ta": "ஓம் சரவணபவ",
        "roman": "Om Saravanabhava",
        "meaning": "The six-letter (Shadakshara) mantra of Lord Murugan. It is chanted to remove fear and for victory.",
        "ta": "முருகப் பெருமானின் ஆறெழுத்து (சடாட்சர) மந்திரம்; பயம் நீங்கவும் வெற்றி பெறவும் ஜபிப்பது.",
    },
    "Skanda Gayatri": {
        "name": "Skanda Gayatri",
        "name_ta": "ஸ்கந்த காயத்ரி",
        "deity": "Murugan",
        "deity_ta": "முருகன்",
        "text_ta": "ஓம் தத்புருஷாய வித்மஹே\nமஹாசேனாய தீமஹி\nதந்நோ ஸ்கந்த ப்ரசோதயாத்",
        "roman": "Om Tatpurushaya vidmahe\nMahasenaya dheemahi\nTanno Skanda prachodayat",
        "meaning": "We meditate on Skanda, the great commander. May He guide us on the right path.",
    },
    "Kubera Mantra": {
        "name": "Kubera Mantra",
        "name_ta": "குபேர மந்திரம்",
        "deity": "Kuberar",
        "deity_ta": "குபேரர்",
        "text_ta": "ஓம் யக்ஷாய குபேராய வைஸ்ரவணாய\nதனதான்யாதிபதயே\nதனதான்ய ஸம்ருத்திம் மே\nதேஹி தாபய ஸ்வாஹா",
        "roman": "Om yakshaya Kuberaya Vaishravanaya\nDhana dhanyadhipataye\nDhana dhanya samriddhim me\nDehi dapaya svaha",
        "meaning": "Kubera, lord of wealth and grain, grant me plenty of wealth and grain.",
    },
    "Lakshmi Gayatri": {
        "name": "Lakshmi Gayatri",
        "name_ta": "லட்சுமி காயத்ரி",
        "deity": "Mahalakshmi",
        "deity_ta": "மகாலட்சுமி",
        "text_ta": "ஓம் மஹாலக்ஷ்ம்யை ச வித்மஹே\nவிஷ்ணுபத்ன்யை ச தீமஹி\nதந்நோ லக்ஷ்மீ ப்ரசோதயாத்",
        "roman": "Om Mahalakshmyai cha vidmahe\nVishnupatnyai cha dheemahi\nTanno Lakshmi prachodayat",
        "meaning": "We meditate on Mahalakshmi, consort of Vishnu. May She guide us.",
    },
    "Maha Mrityunjaya Mantra": {
        "name": "Maha Mrityunjaya Mantra",
        "name_ta": "மகா மிருத்யுஞ்ஜய மந்திரம்",
        "deity": "Shiva",
        "deity_ta": "சிவன்",
        "text_ta": "ஓம் த்ர்யம்பகம் யஜாமஹே\nஸுகந்திம் புஷ்டிவர்த்தனம்\nஉர்வாருகமிவ பந்தனாந்\nம்ருத்யோர் முக்ஷீய மாம்ருதாத்",
        "roman": "Om Tryambakam yajamahe\nSugandhim pushtivardhanam\nUrvarukamiva bandhanan\nMrityor mukshiya mamritat",
        "meaning": "We worship the three-eyed Shiva, fragrant, who nourishes all. As a ripe fruit leaves its stalk, may He free us from death, not from immortality.",
    },
    "Durga Saptashati Dhyanam": {
        "name": "Durga Sloka (Sarva Mangala Mangalye)",
        "name_ta": "துர்கா ஸ்லோகம் (ஸர்வ மங்கள மாங்கல்யே)",
        "deity": "Durga",
        "deity_ta": "துர்க்கை",
        "text_ta": "ஸர்வ மங்கள மாங்கல்யே\nசிவே ஸர்வார்த்த ஸாதிகே\nசரண்யே த்ர்யம்பகே கௌரி\nநாராயணி நமோஸ்து தே",
        "roman": "Sarva mangala mangalye\nShive sarvartha sadhike\nSharanye Tryambake Gauri\nNarayani namostu te",
        "meaning": "Goddess Narayani, most auspicious of all, who fulfils every purpose and gives refuge, I bow to You. From the Devi Mahatmyam.",
    },
}
FIRST_MEANING = "ஓம் சரவணபவ – முருகப் பெருமானின் ஆறெழுத்து மந்திரம்; பயம் நீக்கி வெற்றி அருளும்."


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='MANTRAS'):
        new = dict(TEXTS.get(row.data.get('name')) or {})
        if not new or row.data.get('text_ta'):
            continue
        if 'ta' in new and row.data.get('ta') != FIRST_MEANING:
            del new['ta']
        row.data = {**{k: v for k, v in row.data.items() if k != 'dur'}, **new}
        row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0015_navagraha_picture')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
