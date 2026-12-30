"""Tamil texts of the shipped hospital details; texts changed by the hospital stay as they are."""
from django.db import migrations

TEXTS = {
    'Mon – Sat · 9:00 AM – 1:00 PM, 4:00 – 8:00 PM':
        'திங்கள் – சனி · காலை 9 – மதியம் 1, மாலை 4 – இரவு 8',
    'Manufacturer of Siddha and herbal medicines – lehyam, capsules, choornam, oils and herbal ghee – prepared in-house.':
        'லேகியம், கேப்சூல், சூரணம், எண்ணெய், மூலிகை நெய் ஆகிய சித்த, மூலிகை மருந்துகளை நாங்களே தயாரிக்கிறோம்.',
    'Traditional Siddha consultation with Naadi (pulse) diagnosis, herbal medicines and Siddha therapies.':
        'நாடி பரிசோதனை, மூலிகை மருந்துகள், சித்த சிகிச்சைகளுடன் கூடிய பாரம்பரிய சித்த ஆலோசனை.',
    'Physiotherapy and rehabilitation for back, neck, joint and nerve-related pain, alongside Siddha care.':
        'முதுகு, கழுத்து, மூட்டு, நரம்பு சார்ந்த வலிகளுக்கு சித்த சிகிச்சையுடன் சேர்ந்த பிசியோதெரபி.',
    'Siddha diagnosis through the pulse, followed by a personal treatment and diet plan.':
        'நாடி பார்த்து நோயறிந்து, உங்களுக்கேற்ற சிகிச்சையும் உணவு முறையும் வகுக்கப்படும்.',
    'Traditional pressure-point therapy of the Siddha system.':
        'சித்த மருத்துவத்தின் பாரம்பரிய வர்மப் புள்ளி சிகிச்சை.',
    'Siddha therapeutic massage with medicated oils.':
        'மூலிகை எண்ணெய்களால் செய்யப்படும் சித்த சிகிச்சை மசாஜ்.',
    'Lehyam, choornam, capsules and oils from Viralli Herbal Pharma.':
        'விரல்லி ஹெர்பல் பார்மாவின் லேகியம், சூரணம், கேப்சூல், எண்ணெய்கள்.',
    'Siddha care for joint pain, skin conditions and lifestyle problems.':
        'மூட்டு வலி, தோல் பிரச்சினைகள், வாழ்க்கைமுறை சார்ந்த பிரச்சினைகளுக்கு சித்த சிகிச்சை.',
    'Seasonal diet and daily routine advice according to Siddha principles.':
        'சித்த முறைப்படி பருவத்திற்கேற்ற உணவு, தினசரி பழக்கவழக்க ஆலோசனை.',
    "Supportive Siddha care for children with developmental and neurological conditions, given alongside the child's paediatrician and therapists.":
        'வளர்ச்சி, நரம்பியல் சார்ந்த பிரச்சினைகள் உள்ள குழந்தைகளுக்கு, அவர்களின் குழந்தை மருத்துவர், சிகிச்சையாளர்களுடன் இணைந்து தரும் துணை சித்த சிகிச்சை.',
}
AREAS = {
    'Speech and language delay':
        'பேச்சு, மொழி தாமதம்',
    'Attention and learning difficulties':
        'கவனம், கற்றல் சிரமங்கள்',
    'Developmental delay':
        'வளர்ச்சி தாமதம்',
    'Muscle tone and movement difficulties':
        'தசை, அசைவு சிரமங்கள்',
    'Sleep and behaviour support':
        'தூக்கம், நடத்தை சார்ந்த உதவி',
}
ROWS = {  # shipped title: (shipped text, Tamil title, Tamil text)
    'Fever, cold & infections': ('Consultation and treatment for common illnesses', 'காய்ச்சல், சளி, தொற்று', 'பொதுவான நோய்களுக்கு ஆலோசனையும் சிகிச்சையும்'),
    'BP & sugar check': ('Regular monitoring and lifestyle advice', 'இரத்த அழுத்தம், சர்க்கரை பரிசோதனை', 'தொடர் கண்காணிப்பு, வாழ்க்கைமுறை ஆலோசனை'),
    'Digestive problems': ('Acidity, constipation and appetite issues', 'செரிமானப் பிரச்சினைகள்', 'அசிடிட்டி, மலச்சிக்கல், பசியின்மை'),
    'Skin & allergy': ('Rashes, itching and seasonal allergies', 'தோல், அலர்ஜி', 'தடிப்பு, அரிப்பு, பருவகால அலர்ஜி'),
    "Women's health": ('Menstrual and post-delivery care', 'பெண்கள் நலம்', 'மாதவிடாய், பிரசவத்திற்குப் பிந்தைய கவனிப்பு'),
    'Elderly care': ('Joint pain, weakness and routine check-ups', 'முதியோர் நலம்', 'மூட்டு வலி, பலவீனம், வழக்கமான பரிசோதனை'),
    'Back & neck pain': ('PIVD / disc prolapse, spondylosis', 'முதுகு, கழுத்து வலி', 'டிஸ்க் விலகல் (PIVD), ஸ்பாண்டிலோசிஸ்'),
    'Joint pain': ('Knee, shoulder, frozen shoulder', 'மூட்டு வலி', 'முழங்கால், தோள்பட்டை, உறைந்த தோள்பட்டை'),
    'Nerve & stroke rehab': ('Paralysis and balance recovery', 'நரம்பு, பக்கவாத மறுவாழ்வு', 'பக்கவாதம், உடல் சமநிலை மீட்பு'),
    'Sports & injury rehab': ('Sprains, post-fracture stiffness', 'விளையாட்டுக் காயங்கள்', 'சுளுக்கு, எலும்பு முறிவுக்குப் பின் விறைப்பு'),
    'Post-surgery rehab': ('After knee / spine surgery', 'அறுவை சிகிச்சைக்குப் பின்', 'முழங்கால், முதுகெலும்பு அறுவை சிகிச்சைக்குப் பின்'),
    'Posture & ergonomics': ('Exercises for desk workers', 'உடல் நிலை, அமரும் முறை', 'மேசைப் பணியாளர்களுக்கான உடற்பயிற்சிகள்'),
}


def add(data, key):
    if data.get(key) in TEXTS:
        data.setdefault(key + '_ta', TEXTS[data[key]])


def forwards(apps, schema_editor):
    row = apps.get_model('temple', 'CatalogItem').objects.filter(collection='HOSPITAL').first()
    if not row:
        return
    data = row.data
    add(data, 'timings')
    for unit in data.get('units', []):
        add(unit, 'desc')
    child = data.get('moolaValarchi') or {}
    add(child, 'desc')
    if child.get('areas') == list(AREAS):
        child.setdefault('areas_ta', list(AREAS.values()))
    for item in data.get('siddha', []):  # [English, Tamil, text] + Tamil text
        if len(item) == 3 and item[2] in TEXTS:
            item.append(TEXTS[item[2]])
    for key in ('general', 'physio'):  # [English, text] + Tamil, Tamil text
        for item in data.get(key, []):
            if len(item) == 2 and item[0] in ROWS and item[1] == ROWS[item[0]][0]:
                item.extend(ROWS[item[0]][1:])
    row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0006_prasadam_tamil')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
