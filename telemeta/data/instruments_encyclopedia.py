# -*- coding: utf-8 -*-
"""Organological encyclopedia for Telemeta 2.0 Instruments & Acoustic Taxonomy.

Maps every instrument and Hornbostel–Sachs class to its dedicated, authentic
photograph under /static/telemeta/images/instruments/, plus creation/origin,
original cultural use, orchestral/ensemble use, and brief historical notes.
"""

INST = '/static/telemeta/images/instruments/'
COVERS = '/static/telemeta/images/covers/'

HS_CLASS_IMAGES = {
    '1': INST + 'gong_ageng.jpg',
    '2': INST + 'djembe.jpg',
    '3': INST + 'kora.jpg',
    '4': INST + 'ney.jpg',
    '5': INST + 'theremin.jpg',
}

_RAW_ENCYCLOPEDIA = {
    'algaita': ('algaita.jpg', '15th–16th c., Sahel & Sudanic West Africa', 'Royal court fanfares, praises & ceremonial processions', 'Hausa/Kanuri & Fulbe palace wind ensembles with kettledrums', 'Double-reed conical oboe linked to North African ghaita trade routes.'),
    'analog synthesizer': ('analog_synth.jpg', '1960s, USA & Europe (Moog, Buchla, EMS)', 'Experimental composition, film scoring & sound design', 'Electronic studios, funk, hip-hop, rock & contemporary orchestras', 'Voltage-controlled synthesis reshaped late 20th-century acoustics and sampling.'),
    'asian traditional ensemble': ('gamelan.jpg', '1st millennium BCE onward, East & SE Asia', 'Court ritual, theatre & seasonal temple festivals', 'Heterophonic silk-and-bamboo, gagaku & operatic ensembles', 'Combines plucked/bowed strings, bamboo winds and bronze percussion.'),
    'bagpipe (biniou)': ('bagpipe_biniou.jpg', '17th–18th c., Brittany (France)', 'Rural weddings, harvests & village outdoor dancing', 'Paired with the bombarde in fest-noz & bagad marching bands', 'High-pitched Breton mouth-blown bagpipe anchored in modal dance melody.'),
    'balafon': ('balafon.jpg', '13th c. (Sosso Bala lineage), Mali & Guinea', 'Jeli/griot oral epics, rites of passage & royal counsel', 'West African percussion & vocal ensembles, contemporary Afro-jazz', 'Gourd-resonated wooden xylophone foundational to Mande musical memory.'),
    'biniou & bombarde': ('bagpipe_biniou.jpg', '18th c., Lower Brittany (France)', 'Call-and-response dance accompaniment in open air', 'Sonerion duos & modern Breton bagad pipe bands', 'Traditional shawm-and-bagpipe duo driving gavottes and fest-noz rounds.'),
    'central african polyphony': ('vocal_polyphony.jpg', 'Ancient oral tradition, Central Africa', 'Hunting rituals, funerals & communal celebrations', 'Interlocking vocal choirs with handclaps, bells & drums', 'Dense hocketed multipart singing studied closely by Simha Arom & CREM.'),
    'charango': ('charango.jpg', '16th–17th c., Andean highlands (Bolivia/Peru)', 'Courtship songs, carnivals & mountain fiesta dances', 'Andean folklore ensembles alongside quena, siku & bombo', 'Ten-string lute adapted from Spanish vihuela/guitar into Indigenous tuning.'),
    'chinese opera & pipa': ('pipa.jpg', 'Han–Tang dynasties (2nd c. BCE – 8th c. CE), China', 'Imperial court banquets & dramatic storytelling theatre', 'Kunqu/Peking opera orchestras & modern Chinese symphonic ensembles', 'Pear-shaped four-string lute renowned for rapid tremolo and martial idioms.'),
    'cimbalom': ('cimbalom.jpg', '1874 concert design (Schunda), Hungary & Central Europe', 'Urban cafés, Romani weddings & village dances', 'Central European folk orchestras & classical works (Kodály, Stravinsky)', 'Large trapezoidal hammered dulcimer with damper pedal & chromatic range.'),
    'cuica (friction drum)': ('cuica.jpg', '16th–19th c., West Africa → Brazil', 'Ritual calls & Afro-Brazilian carnival processions', 'Samba baterias & Brazilian popular music ensembles', 'Bamboo stick attached inside a drumhead produces expressive vocalized pitches.'),
    'daf': ('daf.jpg', 'Ancient Persia & Mesopotamia', 'Sufi dhikr ceremonies, Kurdish gatherings & poetry', 'Persian classical ensembles & Middle Eastern frame-drum sections', 'Large ring-lined frame drum providing hypnotic low-end rhythmic cycles.'),
    'darbuka': ('darbuka.jpg', 'Ancient Near East & North Africa', 'Celebrations, folk dance & urban street gatherings', 'Takht/maqam chamber groups & pan-Arab orchestras', 'Goblet drum prized for crisp contrast between resonant dum and sharp tek strokes.'),
    'djembe': ('djembe.jpg', '12th–13th c. Mali Empire, Guinea/Mali/Senegal', 'Initiations, baptisms, agricultural labor & community dances', 'West African ballet troupes & global percussion ensembles', 'Carved hardwood goblet drum producing wide bass, tone, and slap spectrum.'),
    'dungchen (long horn)': ('dungchen.jpg', '11th–14th c., Tibet & Himalayan monasteries', 'Outdoor monastic calls, cham masked dances & rituals', 'Played in pairs inside Tibetan Buddhist temple orchestras', 'Telescopic bronze trumpet up to 4 meters long emitting deep fundamental drones.'),
    'electric guitar': ('electric_guitar.jpg', '1931–1950s, USA (Rickenbacker, Fender, Gibson)', 'Dance-hall amplification over brass & swing drums', 'Jazz, blues, rock, funk, West African highlife & contemporary orchestras', 'Electromagnetic pickups transformed plucked string sustain and timbre globally.'),
    'erhu': ('erhu.jpg', 'Tang–Song dynasties (7th–12th c.), China', 'Storytelling, itinerant street balladry & folk opera', 'Jiangnan sizhu chamber groups & modern Chinese orchestras', 'Two-string python-skin spike fiddle famed for vocal-like vibrato and slides.'),
    'flamenco voice & guitar': ('flamenco_guitar.jpg', '18th–19th c., Andalusia (Spain)', 'Intimate juerga gatherings, cafés cantantes & lament (cante jondo)', 'Solo duo or tablao ensembles with palmas, cajón & dance', 'Fuses Gitano, Andalusian, Sephardi and North African modal inflections.'),
    'gamelan ensemble': ('gamelan.jpg', '8th–12th c., Java & Bali (Indonesia)', 'Court liturgy, shadow puppetry (wayang kulit) & temple rites', 'Full interlocking bronze/bamboo orchestra led by kendang drums', 'Cyclical colotomic music organized around suspended gongs and metallophones.'),
    'guqin': ('guqin.jpg', 'c. 1000 BCE, China', 'Scholar-literati meditation, self-cultivation & calligraphy circles', 'Primarily solo chamber instrument, occasionally paired with xiao flute', 'Seven-string fretless zither carrying one of the oldest written tablatures.'),
    'hindustani classical voice': ('indian_vocal.jpg', '13th–18th c. (Dhrupad & Khayal), North India', 'Court patronage, devotion & time-of-day raga contemplation', 'Soloist supported by tanpura drone, tabla & sarangi/harmonium', 'Microtonal melodic improvisation navigating strict raga grammar and tala cycles.'),
    'idiophone & sonnailles': ('shekere.jpg', 'Prehistoric–present, global (incl. West Africa)', 'Ritual dance cues, livestock signaling & communal rhythm', 'Percussion & vocal polyphony layers anchoring dancers’ footwork', 'Self-sounding ankle bells, rattles and iron blades vital to kinetic groove.'),
    "jew's harp (guimbarde)": ('jew_harp.jpg', 'Antiquity across Eurasia & Central Asia', 'Solo pastime, courtship & shamanic trance harmonics', 'Folk trios, Alpine ensembles & contemporary acoustic fusion', 'Plucked metal/bamboo lamella excites mouth-cavity overtone melodies.'),
    'kemenche': ('kemenche.jpg', 'Medieval Anatolia & Black Sea littoral', 'Village dances (horon), coastal songs & Ottoman court salons', 'Turkish classical fasıl & Black Sea folk ensembles', 'Compact three-string bowed lute played upright on the knee or standing.'),
    'kora': ('kora.jpg', '16th–18th c., Gambia/Senegal/Mali/Guinea', 'Jeli/griot genealogy, praise-singing & royal peace-making', 'Solo narrative performance, kora-ngoni-balafon groups & symphonic cross-overs', '21-string calabash bridge-harp blending harp, lute and polyrhythmic ostinato.'),
    'koto': ('koto.jpg', '7th–8th c. (from Chinese guzheng), Japan', 'Imperial gagaku court music & Edo-period chamber salons', 'Sankyoku trios (with shamisen & shakuhachi) & modern Japanese orchestras', '13-string paulownia zither tuned via movable bridges (ji) in pentatonic scales.'),
    'levantine vocal & oud': ('oud.jpg', 'Medieval–modern, Syria, Lebanon & Iraq', 'Poetry setting (muwashshah), courtyard salons & religious cantillation', 'Classical takht ensembles with qanun, ney, riq & violin', 'Voice and fretless oud share microtonal maqam phrasing and heterophony.'),
    'maqam ensemble': ('qanun.jpg', '9th–20th c. (codified at 1932 Cairo Congress), MENA', 'Art-song suites (wasla), court entertainment & sacred chant', 'Takht / firqa orchestras combining oud, qanun, ney, violin & percussion', 'Modal framework embracing neutral thirds and quarter-tone inflections.'),
    'maraca': ('maraca.jpg', 'Pre-Columbian Indigenous Americas', 'Shamanic healing rites, harvest ceremonies & social dances', 'Afro-Cuban son, salsa, llanera & Latin orchestral percussion sections', 'Paired dried gourd rattles driving crisp subdivision and syncopated swing.'),
    'mbira (sanza)': ('mbira.jpg', '1st millennium CE, Shona (Zimbabwe) & Central Africa', 'Spirit-possession ceremonies (bira) & ancestral remembrance', 'Paired mbira ensembles with hosho gourd rattles & clapping', 'Plucked iron-key lamellophone generating dense interlocking overtone patterns.'),
    'mirliton (kazoo)': ('mirliton.jpg', 'Ancient Africa/Europe; patented USA 1883', 'Carnival parades, voice masking & playful folk commentary', 'Jug bands, skiffle, early jazz & novelty stage ensembles', 'Thin vibrating membrane colors the player’s own humming timbre.'),
    'ney flute': ('ney.jpg', 'c. 4500+ years ago (Ancient Egypt & Persia)', 'Sufi Mevlevi sama ceremonies & pastoral lamentation', 'Foundational wind voice of Ottoman, Arabic & Persian classical ensembles', 'End-blown reed flute prized for its breathy tone and wide microtonal flexibility.'),
    'oud': ('oud.jpg', 'Medieval Mesopotamia & Abbasid Baghdad', 'Court theory treatises, poetry accompaniment & taqsim improvisation', 'Core harmonic-melodic anchor of Arabic & Turkish takht orchestras', 'Fretless pear-shaped lute whose lineage directly birthed the European lute.'),
    'qanun': ('qanun.jpg', '10th–14th c., Levant, Egypt, Turkey & Greece', 'Palace salons, urban café music & maqam tuning reference', 'Lead plucked zither in Arabic/Turkish classical & contemporary orchestras', '72–78 strings equipped with brass levers (mandal) for instant quarter-tone shifts.'),
    'quena': ('quena.jpg', 'Pre-Inca (c. 500 BCE), Peru, Bolivia & Ecuador', 'Seasonal shepherd calls, solstice rites & Andean storytelling', 'Andean chamber & festival ensembles with charango, siku & bombo', 'Notched end-blown cane or bone flute carrying soaring pentatonic melodies.'),
    'rebab': ('rebab.jpg', '8th–10th c., Islamic trade routes → SE Asia', 'Courtly poetry recitation & Javanese/Balinese shadow theatre', 'Melodic leader in Javanese gamelan & North African Andalusian orchestras', 'Long-necked bowed spike fiddle uniting Arab-Malay and Indonesian traditions.'),
    'sacred vocal call': ('vocal_polyphony.jpg', 'Ancient–present, Mediterranean & MENA', 'Liturgical calls to prayer, cantillation & monastic worship', 'Solo antiphonal voice amplified by stone courtyard or synagogue acoustics', 'Unaccompanied melismatic phrasing structured around resonant architectural space.'),
    'santur': ('santur.jpg', 'c. 1st millennium CE, Persia & Iraq', 'Royal courts, classical radif suites & contemplative poetry', 'Persian classical orchestras & Kashmiri/Indian santoor concert halls', 'Hammered trapezoid zither struck with light wooden mallets (mezrab).'),
    'setar': ('setar.jpg', '16th–18th c., Persia (Iran)', 'Intimate Sufi gathering & personal radif modal study', 'Solo recital & small Persian classical chamber ensembles', 'Delicate four-string plucked lute played with the right index fingernail.'),
    'shakuhachi': ('shakuhachi.jpg', '7th–17th c., Japan', 'Zen Buddhist breath meditation (suizen) & honkyoku repertoire', 'Sankyoku trios (with koto & shamisen) & contemporary concert music', 'End-blown bamboo flute prized for nuanced pitch bends and timbral breath.'),
    'shamisen & voice': ('shamisen.jpg', '16th c. (from Okinawan sanshin), Japan', 'Storytelling ballads, kabuki theatre & regional folk song (min’yo)', 'Theatre pits, festival ensembles & solo recital accompaniment', 'Three-string long-necked lute struck with a broad ivory/wood bachi plectrum.'),
    'shamisen & voice (hauta)': ('shamisen.jpg', '18th–19th c. Edo period, Japan', 'Intimate parlor songs & lyrical seasonal vignettes', 'Small chamber vocal-shamisen salons in urban entertainment quarters', 'Refined short vocal form emphasizing subtle phrasing over virtuosic volume.'),
    'shamisen & voice (nagauta)': ('shamisen.jpg', '17th–18th c., Edo/Tokyo (Japan)', 'Kabuki dance-drama narrative accompaniment', 'Hayashi stage ensemble with shamisen choir, taiko, tsuzumi & flutes', 'Literally "long song" — sweeping epic texture of kabuki theatrical music.'),
    'shekere (rattle)': ('shekere.jpg', 'Traditional West Africa (Yoruba/Mande)', 'Processions, ritual praise & communal dance calls', 'Afro-Cuban, Nigerian & contemporary West African percussion orchestras', 'Hollowed calabash woven in beaded netting shaken and struck against the palm.'),
    'siku (panpipe)': ('siku_panpipe.jpg', 'Pre-Inca (Moche/Tiwanaku), Bolivia & Peru', 'Agrarian fertility rites & communal mountain processions', 'Paired interlocking hocket bands (ira & arca) with large drums', 'Two complementary pipe rows shared between musicians who complete one melody.'),
    'sitar': ('sitar.jpg', '14th–18th c., North India', 'Royal court salons & evening raga improvisations', 'Solo classical concert with tabla & tanpura; global orchestral fusion', 'Long-necked fretted lute with sympathetic strings (tarab) creating shimmering sustain.'),
    'steel gong (ageng)': ('gong_ageng.jpg', '9th–14th c., Java & Bali (Indonesia)', 'Marking sacred temporal cycles & royal proclamations', 'Deepest structural anchor of gamelan orchestras', 'Large hand-forged bronze bossed gong whose shimmering pitch marks phrase endings.'),
    'tabla': ('tabla.jpg', '18th c., North India (Delhi & Lucknow)', 'Classical raga accompaniment, court dance (kathak) & rhythmic soloing', 'Primary percussion pair of Hindustani classical & South Asian film orchestras', 'Tuned treble (dayan) and bass (bayan) drums voiced via spoken rhythmic syllables (bols).'),
    'theremin': ('theremin.jpg', '1920 (Léon Theremin), Soviet Russia', 'Early electronic demonstration & concert-hall acoustics', 'Film noir/sci-fi scoring (Hitchcock) & 20th-century avant-garde orchestras', 'Played completely without physical touch by moving hands near two radio antennas.'),
    'traditional voice': ('indian_vocal.jpg', 'Earliest human musical practice, worldwide', 'Oral history, lullabies, ritual lament & communal work songs', 'Unaccompanied solo, antiphonal choirs & instrumental ensembles', 'Foundational carrier of melody, text, microtonality & cultural memory in Telemeta.'),
    'zurna': ('zurna.jpg', 'Ancient Anatolia, Balkans & Caucasus', 'Outdoor weddings, harvest dances & historic military bands', 'Paired with davul bass drum in folk & Ottoman mehter ensembles', 'Piercing double-reed shawm designed to carry melody over vast open landscapes.'),
}

DEFAULT_META = (
    'kora.jpg',
    'Historic regional tradition cataloged in Telemeta',
    'Ceremonial, storytelling, and communal dance contexts',
    'Traditional chamber ensembles, folk groups & comparative archives',
    'Documented inside the Telemeta 2.0 ethnomusicology archive with linked field recordings.',
)


def get_instrument_meta(name):
    key = (name or '').strip().lower()
    entry = _RAW_ENCYCLOPEDIA.get(key)
    if entry is None:
        for k, val in _RAW_ENCYCLOPEDIA.items():
            if k in key or key in k:
                entry = val
                break
    if entry is None:
        entry = DEFAULT_META
    img, creation, orig_use, orch_use, history = entry
    return {
        'image': INST + img + '?v=2',
        'creation': creation,
        'original_use': orig_use,
        'orchestral_use': orch_use,
        'history': history,
    }
