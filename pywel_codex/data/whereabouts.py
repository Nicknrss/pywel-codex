"""Where the people who can join the camp stand, for those the game's files give no spot for.

Gathered by hand from what players published: the Greymane Atlas (https://greymane-atlas.netlify.app) and the
community list it links to, and the quests each person appears in. character: (map place, spot, quest or
mission they appear in, how sure). A spot is the x and z of the map."""

# gear that waits in one chest of the world: no quest hands it out and no level file names it.
# item: the map place its chest is in (the game's own names tie them: DropSet_Beam_OneHandSword_MayaTemple and
# MayaRuins; only the 8th of those ruins, south of Carcano Island, has a cave with chests, where players find it)
FOUND_AT = {
    "Beam_OneHandSword": "Node_MayaRuins_0008",
    "Beam_TwoHandSword": "Node_Garden_of_Trials",
}

# legendary animals roam, and no file of the game says where: the map place players' guides name (PowerPyx,
# Method, Patchcrazy), left out where they disagree. Shown as approximate.
ANIMALS = {
    "Mission_Legendanimal_Whitehorse": "Node_Kwe_SnowleafHaven",
    "Mission_Legendanimal_Blackhorse": "Node_Dem_WisdomTower",
    "Mission_Legendanimal_Redhorse": "Node_Dem_SanctumOfRenunciation",
    "Mission_Legendanimal_GoldenTench": "Node_Her_SunsetVillage",
    "Mission_Legendanimal_GoldenCarp": "Node_Kwe_SnowleafHaven",
    "Mission_Legendanimal_Coelacanth": "Node_Del_SanctumOfDevotion",
    "Mission_Legendanimal_SilverFangs": "Node_Her_HowlingCave",
    "Mission_Legendanimal_Whitebear": "Node_Kwe_IceArrowCave",
    "Mission_Legendanimal_WhiteCrocodile": "Node_Dem_SanctumOfRenunciation",
    "Mission_Legendanimal_Giantbull": "Node_Kwe_FrostStay",
    "Mission_Legendanimal_Purewhitedeer": "Node_Her_SanctumOfSolace",
    "Mission_Legendanimal_Vineddeer": "Node_Dem_SouthernDivineTree",
    "Mission_Legendanimal_Whitelion": "Node_Crim_VarniaGate",
    "Mission_Legendanimal_Phoenix": "Node_Crim_Merchant_Oasis",
}

CITY, REGION, ROAMS = 1, 2, 3  # somewhere in the town, somewhere around, or travelling with no fixed spot

WHERE = {
    # people met in quests, or that no text of the game places
    "NHM_Unique_Natah_1": ("Node_Her_Slum", None, "Mission_Slum_Normal_Start", 0),
    "NHM_Unique_BeggarLeader": ("Node_Her_Slum", None, "Mission_Slum_Normal_Start", 0),
    "NHW_Unique_Selina": ("Node_Her_Slum", None, "Mission_Slum_NobleCure_Normal_Play", REGION),
    "NHM_Unique_Wagon_Village_Chief_1": ("Node_Dem_HayscentFarm", None, "Quest_Node_Dem_AzerianManor_CarriageWorkshop", 0),
    "NHM_Unique_Caldus": ("Node_Crim_CarriageWorkshop_00", None, "Mission_MuiquunVillage_CarriageWorkshop_Normal_Collector", 0),
    "NHM_Unique_Armand": ("Node_Kwe_HorpbothHarpoonery", None, "Mission_HorpbothHarpoonery_Sheep_Normal_Start", 0),
    "NHM_Unique_Fishing_3": (None, (-11324, -4657), None, 0),
    "NHM_Unique_Magnus_102084": ("Node_Her_HernandCastle", None, None, ROAMS),
    "NHM_Unique_Mineral_Trader_1": ("Node_Dem_BulwarkWeaponFactory", None, None, 0),
    "NHM_Unique_Edmar": (None, (-8778, -3492), None, 0),
    "NHM_Unique_Markan_1": ("Node_Dem_PurringtonFarm", None, None, 0),
    "NHW_Unique_Jasper": (None, (-4367, -3745), None, 0),
    "NHW_Unique_Lauren_439": ("Node_Her_MuckrootRanch", None, None, REGION),
    "NHM_Unique_Arlan_440": ("Node_Her_MuckrootRanch", None, None, REGION),
    "NHM_Unique_Matthias_TwoHandSword_50901": ("Node_Kwe_Pailune", None, "Mission_MapmakerStory_Kliff_SteadyBranch", 0),
    "NHM_Unique_Gabriel_200010138": ("Node_Dem_DemenissCathedral", None, "Mission_DemenissCastle_Gabriel", 0),
    "NHM_Unique_Uriel": ("Node_Her_SeniaVillage", (-11016, -5291), "Quest_Node_Her_SeniaVillage_HolyRelic_Normal", 0),
    "NHM_Unique_Freydis": ("Node_Her_SunsetVillage", None, "SunsetVillage_Normal_Start", 0),
    "NHM_Unique_Jordan": ("Node_Del_HawkstoneRuins", None, "Mission_HawkstoneRuins_All_Start", 0),
    "NHM_Serkis_Servant": ("Node_Her_OakenshieldManor_Serkis", None, "Quest_Node_Her_OakenshieldManor_Serkis_FortWarspike_Boss", 0),
    "NHM_Unique_Canyon": ("Node_Crim_HowlsandsCamp", None, "Quest_Node_Crim_HowlsandsCamp_OutLaw", 0),
    "NHM_Unique_Whitman": ("Node_Del_PortDelesyia", None, "Mission_PortDelesyia_LighthouseConstruction_Start", 0),
    "NHM_Unique_Harold": ("Node_Dem_HayroofFarm", None, "Mission_HayroofFarm_WindmillConstruction_Start", 0),
    "NHM_Unique_Emmett": ("Node_Crim_HelmaraVillage", None, "Mission_HelmaraVillage_TransferStationConstruction_Start", REGION),
    "NHM_Unique_Barrendo": ("Node_Her_HernandCastle", None, None, REGION),
    "NHM_Unique_HalsiusHerbalist": ("Node_Her_HalsiusHospital", None, "Mission_HalsiusHospital_BridgeConstruction_Start", 0),
    "NHM_Unique_HalsiusHerbalist_Oswald": ("Node_Her_HalsiusHospital", None, "Mission_HalsiusHospital_BridgeConstruction_Start", REGION),
    "NHM_Unique_Desert_Trader": ("Node_Crim_Merchant_Oasis", None, "Mission_VarniaSaltroadCamp_All_Oasis", 0),
    "NHW_Unique_Quelotien_200020037": ("Node_Crim_DuskwayCamp", None, None, 0),
    "NHW_Unique_Eleanor": ("Node_Her_ScholastoneInstitute", None, "Mission_ScholastoneInstitute_WeightOfKnowledge_Normal_Start", 0),
    **{f"NHM_Unique_Citizen_2002000{n}": ("Node_Del_DewhavenCastle", None, "Quest_Node_Del_DewhavenCastle_Disappeared_Normal", REGION)
       for n in (25, 27, 28, 29, 30)},
    "NHM_Unique_Citizen_Basim": ("Node_Crim_RockVillage", None, "Mission_RockVillage_DeepShadow_Normal_Start", 0),
    "NHM_Hunter_Sidekick": ("Node_Her_GoldleafTradepost", None, "Quest_Node_Her_Friendly_Legendary", 0),
    "NHM_Legendary_Hunter": ("Node_Her_TorchlightCabin", None, "Quest_Node_Her_Friendly_Legendary", 0),
    "NHM_Unique_Evander": ("Node_Ocean_SatyrosIsland_Dock", None, None, 0),
    # shopkeepers of the big towns: where the shop is
"NHM_Unique_Turnuli_200010254": (None, (-10633, -3839), None, 0),  # Turnali
    "NHM_Unique_Geoffroi_200010254": (None, (-7975, -3352), None, 0),  # Jofroy
    "NHM_Unique_Rainier_200010254": (None, (-4492, -3952), None, 0),  # Renier
    "NHM_Unique_Contribution_0001": (None, (-10596, -3793), None, 0),  # Haldwin
    "NHM_Unique_Contribution_2003": (None, (-7862, -3376), None, 0),  # Cobrin
    "NHM_Unique_Contribution_3001": (None, (-4367, -3745), None, 0),  # Fennheim
    "NHM_Unique_Merton_3409": (None, (-10708, -3629), None, 0),  # Merton
    "NHM_Unique_Oswin_3409": (None, (-12025, -1597), None, 0),  # Oswin
    "NHM_Unique_Linbald_100040": (None, (-7974, -3298), None, 0),  # Levald
    "NHW_Unique_Linda_485": (None, (-7920, -3391), None, 0),  # Linda
    "NHW_Merchant_Inn_3839": (None, (-4434, -3908), None, 0),  # Anne
    "NHW_Unique_Dahlia_4009": (None, (-10664, -3838), None, 0),  # Dalia
    "NHW_Unique_Matilda_4009": (None, (-11923, -2129), None, 0),  # Mathilde
    "NHW_Unique_Orlonel_486": (None, (-7976, -3370), None, 0),  # Olanelle
    "NHW_Unique_Martina_3842": (None, (-4479, -3903), None, 0),  # Martina
    "NHW_Unique_Tina_4011": (None, (-10641, -3835), None, 0),  # Tina
    "NHW_Unique_Adelina_4011": (None, (-11890, -2073), None, 0),  # Adrina
    "NHM_Unique_Kike_530": (None, (-7994, -3326), None, 0),  # Kiki
    "NHM_Unique_Aldun_3412": (None, (-10643, -3870), None, 0),  # Alden
    "NHM_Unique_Peregrine_3412": (None, (-11898, -2107), None, 0),  # Peregrine
    "NHM_Unique_Maiden_100028": (None, (-4440, -3941), None, 0),  # Maidon
    "NHM_Unique_Theoric": ("Node_Her_MuckrootRanch", (-10414, -4108), None, 0),  # Theoric
    "NHM_Unique_Roendel": (None, (-11663, -2530), None, 0),  # Lauendell
    "NHM_Unique_Roger_3409": (None, (-10714, -3680), None, 0),  # Roger
    "NHM_Unique_Stephen_3409": (None, (-7755, -3288), None, 0),  # Stephen
    "NHM_Unique_Devella": (None, (-4490, -4108), None, 0),  # Devella
    "NHM_Unique_Her_Barber": (None, (-10602, -3857), None, 0),  # Dalt
    "NHM_Unique_Dem_Barber": (None, (-7949, -3331), None, 0),  # Ortein
    "NHM_Unique_Del_Barber": (None, (-4434, -3891), None, 0),  # Bill
    "NHM_Unique_Bremer_3564": ("Node_Her_MuckrootRanch", (-10414, -4108), None, 0),  # Bremer
    "NHM_ShipManager_01": ("Node_Del_PortDelesyia", (-4298, -4007), None, 0),  # Barrett
}
