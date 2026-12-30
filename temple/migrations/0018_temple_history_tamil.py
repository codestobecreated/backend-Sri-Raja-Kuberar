"""The history of the shipped temples in Tamil too. A history changed by the temple gets no translation of the old text."""
from django.db import migrations

HISTORIES = {
    "poonamallee": ("Sri Navapasana Raja Murugan Temple is a Siddhar Peedam on", "சென்னை வடக்கு பூந்தமல்லி, முருகன் கோவில் தெருவில் உள்ள சித்தர் பீடம் ஸ்ரீ நவபாஷாண ராஜ முருகன் கோயில். ஒன்பது கனிமங்களின் புனிதச் சேர்க்கையான நவபாஷாணத்தின் சித்தர் மரபில் இங்கு முருகப்பெருமான் வழிபடப்படுகிறார். தினசரி அபிஷேகம், சஷ்டி, கிருத்திகை பூஜைகள், அன்னதானம் ஆகியவை பக்தர்களுக்காக நடைபெறுகின்றன."),
    "varahi-salem": ("A powerful shrine of Goddess Varahi near Vazhapadi", "சேலம் வாழப்பாடி அருகில் உள்ள சக்தி வாய்ந்த வாராஹி அம்மன் சன்னதி. அனுபவமுள்ள வேத அர்ச்சகர்கள் நடத்தும் தொடர் யாகங்களுக்கும் சண்டி ஹோமங்களுக்கும் பெயர் பெற்றது."),
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='TEMPLES', slug__in=HISTORIES):
        start, tamil = HISTORIES[row.slug]
        if row.data.get('history', '').startswith(start) and not row.data.get('history_ta'):
            row.data = {**row.data, 'history_ta': tamil}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0017_article_texts')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
