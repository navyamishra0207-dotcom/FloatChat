# Final offline retest

After the full candidate run, I checked how answers addressed both parts of relationship questions, added five attributed notes and tightened evidence selection. The intermediate check exposed a regression. A mention of divergent transport displaced the definition of Ekman transport. Exact definition lookup now checks both generations of curated notes. A dedicated regression test exercises the assistant.

[126 unit and integration tests passed](logs/v11_glossary02_suite.log). These additional 226 offline turns revisit selected cases from the 629-turn benchmark. They are repeated cases. The holdout had already been inspected. The full benchmark and live calls predate these final refinements. Mechanical checks still miss some incomplete answers.

To reproduce, run the two offline commands in the [release guide](V11_RELEASE.md) with a fresh label and append --targeted to each v11_run.py command.

## Dev

[196 turns](V11_glossary02_dev.jsonl), 2 changed answer texts. 8 flagged turns. {'missing scientific evidence': 8}

### 27.0 What do scientists mean by Ekman transport?

Wind stress transfers momentum to the upper ocean. In the ideal steady Ekman model away from the equator, rotation deflects the net transport across the wind, to the right in the Northern Hemisphere and to the left in the Southern Hemisphere. Offshore transport near a coast can draw deeper water upward. [1]

[1] [Ekman transport](<https://repository.library.noaa.gov/view/noaa/22807/noaa_22807_DS1.pdf>) · repository.library.noaa.gov · reference note

### 39.0 How does monsoon reversal affect the Somali Current?

Seasonal monsoon reversals reorganize the Somali Current and its eddies. During the summer monsoon the Great Whirl and Southern Gyre influence different sections of the current. In the central section, local winds and remotely forced Rossby waves also matter. [1]

Southwesterly winds favour coastal upwelling along Somalia and Oman. [2]

**Scientific references**

[1] [Monsoon circulation](<https://os.copernicus.org/articles/17/1677/2021/>) · os.copernicus.org · reference note  
[2] [BG - Reviews and syntheses: Physical and biogeochemical processes associated with upwelling in the Indian Ocean](<https://doi.org/10.5194/bg-18-5967-2021>) · Vinayachandran, Puthenveettil Narayana Menon, Masumoto, Yukio · bg.copernicus.org

## Holdout

[30 turns](V11_glossary02_holdout.jsonl), 5 changed answer texts. 6 flagged turns. {'missing scientific evidence': 6}

### 30.0 What links wind curl and Ekman pumping? Give one reason the relationship might break down.

Wind stress curl describes spatial variation in the stress that winds exert on the sea. Where the resulting Ekman transport diverges, water rises to replace it. Where it converges, water sinks. This vertical motion is called Ekman pumping. Near a coast, alongshore wind also matters. [1]

[1] [Ekman pumping](<https://os.copernicus.org/articles/18/193/2022/>) · os.copernicus.org · reference note

### 37.0 What links air sea exchange and gas saturation? Give one reason the relationship might break down.

Air–sea exchange allows a dissolved gas to approach equilibrium with the atmosphere. Gas saturation also depends on temperature and pressure. Changes in temperature, bubbles and mixing can leave the water out of equilibrium. [1]

“The westward-flowing SEC in the SCTR region provides the conduit for interbasin exchanges that link the Pacific Ocean to the Atlantic Ocean through the Indonesian seas and the Agulhas Current.” [2]

**Scientific references**

[1] [Air sea exchange](<https://repository.library.noaa.gov/view/noaa/29832/noaa_29832_DS1.pdf#page=4>) · repository.library.noaa.gov · reference note  
[2] [BG - Reviews and syntheses: Physical and biogeochemical processes associated with upwelling in the Indian Ocean](<https://doi.org/10.5194/bg-18-5967-2021>) · Vinayachandran, Puthenveettil Narayana Menon, Masumoto, Yukio · bg.copernicus.org

### 43.0 What links remote forcing and coastal sea level? Give one reason the relationship might break down.

Remote forcing can affect coastal sea level when waves carry a disturbance along a boundary. In simulations of the Indian Ocean, coastal trapped waves propagated along western Australia. Local winds also contribute, so a sea level change cannot be assigned to remote forcing from one station alone. [1]

[1] [Remote forcing](<https://os.copernicus.org/articles/18/193/2022/>) · os.copernicus.org · reference note

### 45.0 What links surface flux and sea breezes? Give one reason the relationship might break down.

Sea breezes develop when daytime heating raises land temperature faster than the temperature of nearby water. The resulting pressure difference drives air inland near the surface. The contrast in heating matters more than the surface heat flux over the ocean alone. [1]

[1] [Coastal winds](<https://cimss.ssec.wisc.edu/wxwise/seabrz.html>) · cimss.ssec.wisc.edu · reference note

### 48.0 What links monsoon reversals and eddies? Give one reason the relationship might break down.

Seasonal monsoon reversals reorganize the Somali Current and its eddies. During the summer monsoon the Great Whirl and Southern Gyre influence different sections of the current. In the central section, local winds and remotely forced Rossby waves also matter. [1]

[1] [Monsoon circulation](<https://os.copernicus.org/articles/17/1677/2021/>) · os.copernicus.org · reference note
