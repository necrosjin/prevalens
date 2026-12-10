"""Field pack: zoology, botany and ecology."""

PACK = {
    "key": "ecology",
    "label": "Zoology, botany and ecology",
    "covers": "Animal and plant science, ecology, environmental biology and conservation",
    "intro": "For students who study animals, plants and the places they live: where species occur, what "
             "threatens them, how they respond to change, and how people use and protect them.",
    "map": {
        "title": "Organism group x process or threat",
        "intro": "Groups of organisms and ecosystems (rows) crossed with the main processes and threats "
                 "that act on them (columns). For each cell, check how much work already exists, whether "
                 "you can reach the sites or samples, and what the field or laboratory work would cost, "
                 "then mark it.",
        "rows_label": "Organism group",
        "columns_label": "Process or threat",
        "columns": [
            {"key": "habitat", "code": "H", "label": "Habitat change and land use",
             "definition": "Loss, fragmentation or conversion of habitat: forest clearing, farming, "
                           "urban growth, dams and roads.",
             "cost_note": "Field surveys are moderate in cost (travel and time in the field); land-cover "
                          "change from free satellite imagery and GIS is cheap."},
            {"key": "climate", "code": "C", "label": "Climate and environmental stress",
             "definition": "Heat, drought, floods, salinity and seasonal shifts, and how organisms "
                           "respond to them.",
             "cost_note": "Weather records and climate layers are free; controlled stress experiments "
                          "are moderate if a greenhouse or growth room is available; field monitoring "
                          "across seasons mainly costs time."},
            {"key": "pollution", "code": "P", "label": "Pollution and contaminants",
             "definition": "Heavy metals, pesticides, plastics, effluents and other contaminants in "
                           "organisms, water, soil and air.",
             "cost_note": "Laboratory analysis of metals, pesticides or microplastics is costly per "
                          "sample, so plan sample numbers and instrument access early; bioindicator "
                          "surveys are cheaper."},
            {"key": "invasive", "code": "I", "label": "Invasive species and disease",
             "definition": "Introduced plants and animals, pests, and diseases of wildlife and plants.",
             "cost_note": "Field surveys and GIS mapping of spread are cheap to moderate; detecting "
                          "pathogens with molecular tests is costly."},
            {"key": "use", "code": "U", "label": "Use and conservation",
             "definition": "Harvest, hunting, trade, traditional use, protected areas and conservation "
                           "action.",
             "cost_note": "Interviews, market surveys and department records are cheap to moderate; "
                          "permits for protected areas or protected species can take a long time."},
        ],
        "rows": [
            {"code": "MAM", "name": "Mammals"},
            {"code": "BIRD", "name": "Birds"},
            {"code": "FISH", "name": "Fish and aquatic life"},
            {"code": "HERP", "name": "Reptiles and amphibians"},
            {"code": "INV", "name": "Insects and other invertebrates"},
            {"code": "CROP", "name": "Plants and crops"},
            {"code": "VEG", "name": "Wild plants and vegetation"},
            {"code": "ECO", "name": "Soil and freshwater ecosystems"},
        ],
        "cells": {
            "MAM-H": "Mammal occurrence in forest fragments and farmland edges; human-wildlife conflict "
                     "near expanding settlements",
            "MAM-C": "Seasonal shifts in the elevation or activity of mountain mammals; water use and heat "
                     "stress in desert mammals",
            "MAM-P": "Heavy metals in hair or tissue of small mammals near industrial areas; secondary "
                     "rodenticide exposure in predators",
            "MAM-I": "Pathogens shared between livestock and wild herbivores; free-roaming dogs as "
                     "predators and competitors of wildlife",
            "MAM-U": "Mammal use of protected areas versus surrounding land; community attitudes to large "
                     "carnivores; records of wildlife trade seizures",
            "BIRD-H": "Bird diversity along an urban to rural gradient; waterbird counts at shrinking "
                      "wetlands",
            "BIRD-C": "Arrival dates of migratory birds across years; heat effects on nesting success",
            "BIRD-P": "Heavy metals in feathers of wetland birds; veterinary drug residues and vulture "
                      "feeding sites",
            "BIRD-I": "Common myna or house crow as competitors of native birds; avian pox or avian "
                      "influenza in wild birds",
            "BIRD-U": "Trapping and trade of songbirds and parrots in bird markets; waterbird use of "
                      "protected wetlands",
            "FISH-H": "Fish communities above and below dams or barrages; loss of spawning habitat to "
                      "sand mining",
            "FISH-C": "Water temperature and the growth or condition of fish; drought and fish survival in "
                      "seasonal wetlands",
            "FISH-P": "Heavy-metal accumulation in freshwater fish of urban rivers; microplastics in fish "
                      "guts",
            "FISH-I": "Introduced tilapia or carps and their effects on native fish; parasites of farmed "
                      "and wild fish",
            "FISH-U": "Catch composition in small-scale fisheries; length-weight relationships and size at "
                      "maturity of commercially caught fish",
            "HERP-H": "Amphibian diversity in rice fields versus natural wetlands; road mortality of "
                      "reptiles and amphibians",
            "HERP-C": "Temperature and breeding activity of frogs; thermal ecology of lizards",
            "HERP-P": "Pesticide effects on tadpole growth and development; heavy metals in frogs near "
                      "polluted streams",
            "HERP-I": "Screening amphibians for chytrid fungus; released pet turtles such as the "
                      "red-eared slider",
            "HERP-U": "Trade in freshwater turtles; community perceptions and killing of snakes",
            "INV-H": "Butterfly or dragonfly diversity across land uses; pollinators in crop fields with "
                     "and without field margins",
            "INV-C": "Temperature and the life cycle of crop pests; rainfall and desert locust breeding "
                     "areas",
            "INV-P": "Pesticide effects on honeybees; aquatic macroinvertebrates as indicators of river "
                     "pollution",
            "INV-I": "Fall armyworm in maize; Varroa mite and other pests of honeybee colonies",
            "INV-U": "Beekeeping practices and colony health; collection and trade of insects such as "
                     "silk moths or edible insects",
            "CROP-H": "Loss of traditional crop landraces as farming changes; weed flora under different "
                      "cropping systems",
            "CROP-C": "Heat and drought tolerance of wheat or rice varieties; salinity stress and seedling "
                      "growth",
            "CROP-P": "Heavy metals in vegetables irrigated with wastewater; pesticide residues on fruits "
                      "and vegetables",
            "CROP-I": "Invasive weeds such as parthenium in crop fields; surveys of fungal or viral crop "
                      "diseases",
            "CROP-U": "Farmer seed saving and landrace conservation; cultivation of medicinal and aromatic "
                      "plants",
            "VEG-H": "Forest cover change mapped from satellite imagery; plant diversity along grazing or "
                     "road gradients",
            "VEG-C": "Flowering time or treeline shifts on mountains; drought and rangeland vegetation "
                     "cover",
            "VEG-P": "Roadside plants as indicators of air pollution; dust and heavy metals on leaves of "
                     "urban trees",
            "VEG-I": "Spread of invasive shrubs and trees such as mesquite (Prosopis) or Lantana; their "
                     "effects on native plant diversity",
            "VEG-U": "Ethnobotany and harvest of wild medicinal plants; fuelwood collection and forest "
                     "regeneration",
            "ECO-H": "Wetland loss mapped from satellite images; soil fauna under different land uses",
            "ECO-C": "Seasonal water level and water quality of lakes and wetlands; soil microbial "
                     "activity under drought",
            "ECO-P": "Microplastics in river sediments; water quality and macroinvertebrate indices "
                     "downstream of industry",
            "ECO-I": "Water hyacinth and other invasive aquatic plants in lakes and canals",
            "ECO-U": "Ecosystem services of urban wetlands; management of protected or Ramsar wetlands",
        },
    },
    "lenses": {
        "causes": {"label": "Pressures and drivers",
                   "question": "What is changing species, populations or ecosystems, and why?",
                   "description": "Human and environmental pressures such as habitat loss, pollution, "
                                  "climate extremes and overharvesting. Topics here usually ask whether a "
                                  "pressure is linked to a change in abundance, diversity, growth or "
                                  "health."},
        "groups": {"label": "Species, populations and communities",
                   "question": "Which organisms, communities or people are most affected or most in need "
                               "of study?",
                   "description": "Threatened species, pollinators, keystone species, crop wild relatives "
                                  "and the local communities that depend on nature. Topics here describe "
                                  "or protect a group: where it lives, how it is doing and what threatens "
                                  "it."},
        "health_system": {"label": "Management and institutions",
                          "question": "Are the bodies that manage nature doing their job, and how could "
                                      "they do it better?",
                          "description": "Protected areas, wildlife, forestry and fisheries departments, "
                                         "botanical gardens, zoos and citizen science networks. Topics "
                                         "here evaluate how well a management action or institution "
                                         "works."},
        "data": {"label": "Data sources",
                 "question": "What data already exist that could answer a question?",
                 "description": "Biodiversity databases, herbarium and museum collections, satellite "
                                "imagery, monitoring plots and weather records. A data-route thesis is "
                                "cheaper than fieldwork, but check the quality and coverage of the data "
                                "for your area early."},
        "methods": {"label": "Methods",
                    "question": "What method could add something new here?",
                    "description": "Field, laboratory and computer methods, from transects and camera "
                                   "traps to environmental DNA and species distribution models. A familiar "
                                   "question answered with a better method can be a real contribution and "
                                   "a skill for a PhD."},
        "cost": {"label": "Value and economics",
                 "question": "What is nature worth, and what do losses and conservation cost?",
                 "description": "The money side of ecology: the value of ecosystem services, losses from "
                                "pests and wildlife conflict, and the costs and benefits of restoration. "
                                "Such figures help decision makers compare options."},
        "priorities": {"label": "Priority lists and policy",
                       "question": "What do national bodies and international agreements say is urgent?",
                       "description": "Global biodiversity targets, conventions and national strategies. A "
                                      "topic that serves a stated priority is easier to justify, fund and "
                                      "publish. Check each document's current version and what it "
                                      "actually says."},
    },
    "lens_items": {
        "causes": [
            {"name": "Forest clearing and habitat fragmentation",
             "description": "Conversion of forest and other natural habitat into farmland, settlements or "
                            "roads, leaving smaller and more isolated patches.",
             "why_it_matters": "One of the main drivers of biodiversity loss; easy to measure with "
                               "satellite imagery and link to field surveys.",
             "examples": "Bird or mammal diversity in forest patches of different sizes; forest cover "
                         "change around a protected area.",
             "framing_hint": {"role": "exposure", "question_type": "spatial",
                              "design": "spatial_analysis", "unit": "area"}},
            {"name": "Urbanisation and urban expansion",
             "description": "Growth of towns and cities into farmland and natural areas, with more "
                            "buildings, roads, light and noise.",
             "why_it_matters": "Changes which species survive near people; urban sites are close to most "
                               "universities and cheap to survey.",
             "examples": "Bird or butterfly diversity along an urban to rural gradient; tree cover and "
                         "urban heat.",
             "framing_hint": {"role": "exposure", "question_type": "distribution",
                              "design": "cross_sectional", "unit": "area"}},
            {"name": "Agricultural intensification and pesticides",
             "description": "More intensive farming with heavy pesticide and fertiliser use, larger "
                            "fields and fewer hedges or field margins.",
             "why_it_matters": "Affects pollinators, natural pest enemies, soil life and water quality on "
                               "a very large share of the land.",
             "examples": "Pollinator diversity on farms with high and low pesticide use; pesticide "
                         "effects on earthworms.",
             "framing_hint": {"role": "exposure", "question_type": "risk_factors",
                              "design": "cross_sectional", "unit": "area"}},
            {"name": "Water scarcity, dams and altered river flow",
             "description": "Reduced or regulated river flow from dams, barrages, canals and water "
                            "extraction, and drying of wetlands.",
             "why_it_matters": "Freshwater species depend on flow and connectivity; changes are often "
                               "visible in fish and waterbird communities.",
             "examples": "Fish communities above and below a barrage; wetland area and waterbird numbers "
                         "across years.",
             "framing_hint": {"role": "exposure", "question_type": "distribution",
                              "design": "cross_sectional", "unit": "area"}},
            {"name": "Plastic and microplastic pollution",
             "description": "Plastic waste and tiny plastic particles in rivers, soils, sediments and "
                            "the bodies of animals.",
             "why_it_matters": "A growing concern with simple field methods but few local studies in "
                               "many countries.",
             "examples": "Microplastics in fish guts from different river stretches; plastic in river "
                         "sediments near towns.",
             "framing_hint": {"role": "exposure", "question_type": "distribution",
                              "design": "cross_sectional", "measure": "counts_description",
                              "unit": "sample_isolate"}},
            {"name": "Heavy metals and industrial effluents",
             "description": "Metals such as lead, cadmium and chromium entering water, soil and food "
                            "chains from industry, traffic and wastewater.",
             "why_it_matters": "They build up in organisms and can harm wildlife and people who eat fish "
                               "or vegetables; analysis needs laboratory access.",
             "examples": "Metal levels in fish from clean and polluted river sites; metals in vegetables "
                         "irrigated with wastewater.",
             "framing_hint": {"role": "exposure", "question_type": "distribution",
                              "design": "cross_sectional", "unit": "sample_isolate"}},
            {"name": "Climate extremes: heat, drought and floods",
             "description": "Heatwaves, long dry spells, heavy rain and floods, and longer-term shifts in "
                            "temperature and rainfall.",
             "why_it_matters": "Shapes where species can live and when they breed or flower; free climate "
                               "data make modelling possible on a small budget.",
             "examples": "Future suitable habitat for a mountain species; drought and rangeland "
                         "vegetation cover.",
             "framing_hint": {"role": "exposure", "question_type": "prediction", "design": "modelling",
                              "unit": "area"}},
            {"name": "Overharvesting, hunting and trapping",
             "description": "Taking plants or animals from the wild faster than they can recover, for "
                            "food, medicine, pets or sale.",
             "why_it_matters": "A direct threat to many birds, turtles, fish and medicinal plants, and "
                               "linked to local livelihoods.",
             "examples": "Harvest pressure on a wild medicinal plant; bird trapping around a wetland.",
             "framing_hint": {"role": "exposure", "question_type": "risk_factors",
                              "design": "cross_sectional"}},
            {"name": "Overgrazing and rangeland degradation",
             "description": "Grazing by livestock beyond what vegetation can recover from, leading to "
                            "bare soil and loss of palatable plants.",
             "why_it_matters": "Common in dry and mountain areas; fenced plots (exclosures) allow a "
                               "simple field experiment.",
             "examples": "Plant cover and diversity inside and outside grazing exclosures.",
             "framing_hint": {"role": "exposure", "question_type": "causal_effect",
                              "design": "field_experiment", "measure": "mean_difference", "unit": "area"}},
            {"name": "Invasive alien species",
             "description": "Plants, animals and pathogens introduced outside their natural range that "
                            "spread and harm native species or crops.",
             "why_it_matters": "A major driver of biodiversity loss and crop damage; spread can be mapped "
                               "cheaply with field records and GIS.",
             "examples": "Distribution of an invasive weed along roads and canals; effect of an invasive "
                         "shrub on native plant diversity.",
             "framing_hint": {"role": "exposure", "question_type": "spatial",
                              "design": "spatial_analysis", "unit": "area"}},
            {"name": "Soil salinity and waterlogging",
             "description": "Build-up of salts and a high water table in irrigated soils.",
             "why_it_matters": "Limits crop growth and changes natural vegetation; its effects on plants "
                               "can be tested in pots under controlled conditions.",
             "examples": "Salt tolerance of crop varieties at the seedling stage; vegetation on saline "
                         "and normal soils.",
             "framing_hint": {"role": "exposure", "question_type": "causal_effect",
                              "design": "lab_experiment", "measure": "mean_difference"}},
        ],
        "groups": [
            {"name": "Threatened and endemic species",
             "description": "Species listed as threatened on global or national red lists, and species "
                            "found only in one region.",
             "why_it_matters": "Basic data on their distribution and numbers are often missing, and "
                               "conservation plans need them.",
             "examples": "Distribution survey of a threatened species; habitat use of an endemic plant.",
             "framing_hint": {"role": "population", "question_type": "distribution",
                              "design": "cross_sectional"}},
            {"name": "Pollinators",
             "description": "Bees, flies, butterflies, moths and other animals that carry pollen between "
                            "flowers.",
             "why_it_matters": "Needed by many crops and wild plants; many groups are poorly known in "
                               "much of the world.",
             "examples": "Pollinator visitors of a fruit crop; wild bee diversity across land uses.",
             "framing_hint": {"role": "population", "question_type": "distribution",
                              "design": "cross_sectional", "unit": "area"}},
            {"name": "Keystone species and ecosystem engineers",
             "description": "Species whose effect on their ecosystem is large relative to their numbers, "
                            "such as top predators, fig trees, beavers or termites.",
             "why_it_matters": "Losing them can change a whole community, so studying them has wide "
                               "relevance.",
             "examples": "Role of a fruiting tree in feeding birds; termite mounds and soil properties.",
             "framing_hint": {"role": "population"}},
            {"name": "Crop wild relatives",
             "description": "Wild plant species closely related to crops, which carry genes for traits "
                            "such as drought or disease tolerance.",
             "why_it_matters": "A resource for plant breeding that is often unmapped and unprotected.",
             "examples": "Mapping populations of wild relatives of wheat or rice; genetic diversity of a "
                         "crop wild relative.",
             "framing_hint": {"role": "population", "question_type": "spatial",
                              "design": "spatial_analysis"}},
            {"name": "Urban wildlife",
             "description": "Birds, bats, reptiles, insects and other animals living in towns, parks and "
                            "campuses.",
             "why_it_matters": "Close and cheap to study, and important for urban planning and green "
                               "spaces.",
             "examples": "Bird diversity in parks of different sizes; bat activity along urban streets.",
             "framing_hint": {"role": "population", "question_type": "distribution",
                              "design": "cross_sectional", "unit": "area"}},
            {"name": "Migratory waterbirds",
             "description": "Ducks, geese, waders and other birds that move between breeding and "
                            "wintering wetlands.",
             "why_it_matters": "They depend on a chain of wetlands across countries, so local counts "
                               "feed international monitoring.",
             "examples": "Waterbird counts at a wetland across seasons; disturbance and waterbird "
                         "numbers.",
             "framing_hint": {"role": "population", "question_type": "distribution",
                              "design": "cross_sectional", "unit": "area"}},
            {"name": "Freshwater fish and invertebrates",
             "description": "Fish, snails, mussels, crustaceans and insect larvae of rivers, lakes and "
                            "wetlands.",
             "why_it_matters": "Freshwater life is among the most threatened, and many species are good "
                               "indicators of water quality.",
             "examples": "Macroinvertebrate communities along a river; condition of native fish in "
                         "polluted and clean stretches.",
             "framing_hint": {"role": "population", "unit": "sample_isolate"}},
            {"name": "Amphibians and reptiles",
             "description": "Frogs, toads, lizards, snakes and turtles.",
             "why_it_matters": "Sensitive to habitat change, pollution and disease, and often understudied "
                               "compared with birds and mammals.",
             "examples": "Amphibian diversity in farmland ponds; habitat use of a freshwater turtle.",
             "framing_hint": {"role": "population", "unit": "animal"}},
            {"name": "Medicinal and useful wild plants",
             "description": "Wild plants collected for medicine, food, fodder, fuel or sale.",
             "why_it_matters": "Linked to both conservation and livelihoods; some are harvested faster "
                               "than they regrow.",
             "examples": "Population status of a harvested medicinal plant; documentation of plant uses "
                         "in a valley.",
             "framing_hint": {"role": "population", "unit": "area"}},
            {"name": "Soil organisms",
             "description": "Earthworms, mites, springtails, fungi and bacteria that live in soil.",
             "why_it_matters": "They drive soil fertility and decomposition but are rarely surveyed.",
             "examples": "Earthworm abundance under different farming practices; soil fauna in forest "
                         "and cropland.",
             "framing_hint": {"role": "population", "unit": "sample_isolate"}},
            {"name": "Communities living with wildlife conflict",
             "description": "Farmers and herders who lose crops or livestock to wild animals such as "
                            "large carnivores, wild boar or monkeys.",
             "why_it_matters": "Losses shape attitudes and retaliation, which decide whether "
                               "conservation works.",
             "examples": "Crop or livestock losses to wildlife and their risk factors; attitudes to a "
                         "large carnivore.",
             "framing_hint": {"role": "population", "question_type": "risk_factors",
                              "design": "cross_sectional", "unit": "household"}},
            {"name": "Local communities that depend on nature",
             "description": "People who rely on forests, rangelands, rivers and wetlands for food, fuel, "
                            "fodder, medicine or income.",
             "why_it_matters": "Their knowledge and practices can support or undermine conservation.",
             "examples": "Knowledge and use of wild plants in a village; attitudes to a nearby protected "
                         "area.",
             "framing_hint": {"role": "population", "question_type": "kap",
                              "design": "cross_sectional", "measure": "knowledge_score",
                              "unit": "household"}},
        ],
        "health_system": [
            {"name": "Protected areas and their management",
             "description": "National parks, wildlife sanctuaries, game reserves and other areas set "
                            "aside for nature, and how they are managed.",
             "why_it_matters": "Comparing species or habitat inside and outside a protected area tests "
                               "whether protection works.",
             "examples": "Vegetation cover inside and outside a park; mammal records in protected and "
                         "unprotected forest.",
             "framing_hint": {"role": "setting", "question_type": "causal_effect",
                              "design": "quasi_experimental", "unit": "area"}},
            {"name": "Wildlife departments and law enforcement",
             "description": "Government bodies that issue hunting permits, patrol protected areas and "
                            "act against illegal trade.",
             "why_it_matters": "Their records show which species are traded or hunted and how "
                               "enforcement has changed.",
             "examples": "Analysis of wildlife seizure records; patrol effort and illegal activity.",
             "framing_hint": {"role": "setting", "design": "records_analysis", "unit": "record"}},
            {"name": "Forestry departments and plantations",
             "description": "Bodies that manage state forests, tree planting schemes and nurseries.",
             "why_it_matters": "Large planting efforts raise questions about survival, species choice "
                               "and value for biodiversity.",
             "examples": "Survival of planted saplings by species; bird diversity in plantations versus "
                         "natural forest.",
             "framing_hint": {"role": "setting", "question_type": "distribution",
                              "design": "cross_sectional", "unit": "area"}},
            {"name": "Fisheries departments and hatcheries",
             "description": "Bodies that license fishing, keep landing records and stock fish from "
                            "hatcheries.",
             "why_it_matters": "Catch and stocking records can show trends in fish stocks and the spread "
                               "of introduced species.",
             "examples": "Trends in recorded catch by species; fish species stocked into reservoirs.",
             "framing_hint": {"role": "setting", "design": "records_analysis", "unit": "record"}},
            {"name": "Botanical gardens, herbaria and seed banks",
             "description": "Institutions that grow, store and document plants and seeds.",
             "why_it_matters": "They hold reference material and are partners for plant conservation "
                               "and identification.",
             "examples": "Germination of stored seeds of a threatened plant; conservation status of "
                         "species held in a garden.",
             "framing_hint": {"role": "setting"}},
            {"name": "Zoos, rescue centres and captive breeding",
             "description": "Facilities that keep, rehabilitate or breed wild animals.",
             "why_it_matters": "Welfare, health and breeding success in captivity are researchable and "
                               "relevant to conservation.",
             "examples": "Behaviour and welfare of a captive species; parasites in zoo animals.",
             "framing_hint": {"role": "setting", "unit": "animal"}},
            {"name": "Citizen science networks",
             "description": "Programmes where volunteers record birds, butterflies, plants and other "
                            "species, often through apps.",
             "why_it_matters": "Produce large datasets cheaply, but with biases a thesis can measure or "
                               "correct.",
             "examples": "Spatial bias in citizen science records of a region; comparing volunteer and "
                         "expert surveys.",
             "framing_hint": {"role": "setting", "design": "records_analysis", "unit": "record"}},
            {"name": "Agricultural extension and plant protection",
             "description": "Services that advise farmers on pests, pesticides, seeds and soil.",
             "why_it_matters": "Shape pesticide use and pest management on farms, and so affect "
                               "biodiversity on farmland.",
             "examples": "Farmer knowledge of integrated pest management; pesticide advice given at "
                         "shops.",
             "framing_hint": {"role": "setting", "question_type": "kap", "design": "cross_sectional",
                              "unit": "person"}},
            {"name": "Environmental protection agencies and impact assessment",
             "description": "Bodies that regulate pollution and review the environmental impact of new "
                            "projects.",
             "why_it_matters": "Whether impact assessments cover biodiversity well is a practical and "
                               "under-studied question.",
             "examples": "Coverage of biodiversity in environmental impact reports; compliance of "
                         "factories with effluent rules.",
             "framing_hint": {"role": "setting", "design": "qualitative"}},
            {"name": "Community-based conservation",
             "description": "Conservation run with or by local communities, such as community reserves, "
                            "community-managed hunting or forest committees.",
             "why_it_matters": "Can succeed where state protection alone does not; studying how and why "
                               "is useful to managers.",
             "examples": "Views of community members on a conservation scheme; wildlife status in "
                         "community-managed areas.",
             "framing_hint": {"role": "setting", "design": "qualitative", "unit": "person"}},
            {"name": "Wetland and water management bodies",
             "description": "Irrigation, water and wetland authorities that decide how water is shared "
                            "and wetlands are managed.",
             "why_it_matters": "Their decisions set water levels that wetland plants, fish and birds "
                               "depend on.",
             "examples": "Water level management and waterbird use of a wetland; stakeholder views on "
                         "wetland use.",
             "framing_hint": {"role": "setting"}},
        ],
        "data": [
            {"name": "GBIF species occurrence records",
             "description": "The Global Biodiversity Information Facility, a free database of species "
                            "records from museums, surveys and citizen science.",
             "why_it_matters": "A ready source for distribution maps and species distribution models; "
                               "records need cleaning for errors and bias.",
             "examples": "Species distribution model of a threatened plant from occurrence records.",
             "framing_hint": {"role": "data", "question_type": "prediction", "design": "modelling",
                              "unit": "record"}},
            {"name": "IUCN Red List assessments",
             "description": "Global assessments of the extinction risk of species, with range maps and "
                            "notes on threats.",
             "why_it_matters": "Show which species are threatened and which lack data, which can point "
                               "to a gap.",
             "examples": "Threats recorded for the threatened species of a region; data-deficient species "
                         "that need surveys.",
             "framing_hint": {"role": "data", "design": "records_analysis", "unit": "record"}},
            {"name": "eBird and other citizen science records",
             "description": "Bird checklists and other species records submitted by volunteers, many of "
                            "them free to download.",
             "why_it_matters": "Large and growing datasets for distribution, seasonality and trends.",
             "examples": "Seasonal occurrence of migratory birds from checklists; urban bird diversity "
                         "from citizen science data.",
             "framing_hint": {"role": "data", "question_type": "distribution",
                              "design": "records_analysis", "unit": "record"}},
            {"name": "Herbarium and museum collections",
             "description": "Preserved plant and animal specimens with collection dates and places.",
             "why_it_matters": "Hold historical records that show past ranges and change over time; "
                               "many are being digitised.",
             "examples": "Past and present range of a plant from herbarium records; flowering time "
                         "change from specimen dates.",
             "framing_hint": {"role": "data", "design": "records_analysis", "unit": "record"}},
            {"name": "Satellite imagery and land-cover maps",
             "description": "Free imagery from missions such as Landsat and Sentinel, and global "
                            "land-cover and vegetation index products.",
             "why_it_matters": "Measure habitat change over large areas and many years at little cost.",
             "examples": "Forest or wetland change around a protected area; vegetation index and "
                         "rainfall in rangelands.",
             "framing_hint": {"role": "data", "question_type": "spatial", "design": "spatial_analysis",
                              "unit": "area"}},
            {"name": "Climate and weather datasets",
             "description": "Records from meteorological services and gridded global climate layers "
                            "such as WorldClim.",
             "why_it_matters": "Needed for species distribution models and for linking ecology to "
                               "weather.",
             "examples": "Climate layers in a habitat suitability model; temperature and the timing of "
                         "insect emergence.",
             "framing_hint": {"role": "data", "question_type": "prediction", "design": "modelling"}},
            {"name": "Long-term monitoring plots and counts",
             "description": "Repeated surveys at fixed places, such as forest plots, waterbird counts or "
                            "fish surveys.",
             "why_it_matters": "Show trends that a single survey cannot; ask universities and departments "
                               "what they hold.",
             "examples": "Trends in waterbird counts at a wetland; tree growth in permanent forest plots.",
             "framing_hint": {"role": "data", "design": "records_analysis", "unit": "record"}},
            {"name": "DNA sequence and barcode databases",
             "description": "Public databases of DNA sequences such as GenBank and the Barcode of Life "
                            "Data System (BOLD).",
             "why_it_matters": "Reference sequences for identifying specimens and for comparing your "
                               "sequences with those from other regions.",
             "examples": "Identifying fish or insects by comparing barcodes with reference databases.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis", "unit": "sample_isolate"}},
            {"name": "Soil and terrain data",
             "description": "Global and national maps of soil properties, elevation and terrain.",
             "why_it_matters": "Free layers that help explain where plants and animals occur.",
             "examples": "Soil and elevation as predictors in a plant distribution model.",
             "framing_hint": {"role": "data", "question_type": "spatial", "design": "spatial_analysis",
                              "unit": "area"}},
            {"name": "Department records on forests, fisheries and wildlife",
             "description": "Records kept by forestry, fisheries and wildlife departments, such as "
                            "plantation, catch, permit and seizure records.",
             "why_it_matters": "May hold years of data that have never been analysed; access needs "
                               "permission.",
             "examples": "Trends in fish landings by species; species recorded in wildlife seizures.",
             "framing_hint": {"role": "data", "design": "records_analysis", "unit": "record"}},
            {"name": "Published studies for review and meta-analysis",
             "description": "All published studies on a question, gathered for a systematic review.",
             "why_it_matters": "Feasible with no field budget, and a regional review can be the first of "
                               "its kind.",
             "examples": "Systematic review of heavy metals in freshwater fish of a region; review of "
                         "ethnobotanical studies.",
             "framing_hint": {"role": "data", "question_type": "review", "design": "systematic_review",
                              "measure": "pooled_estimate"}},
        ],
        "methods": [
            {"name": "Field surveys with transects, point counts and quadrats",
             "description": "Standard ways of counting animals and plants along lines, at points or in "
                            "fixed plots.",
             "why_it_matters": "The core of most ecology theses; good design and repeat visits make the "
                               "results trustworthy.",
             "examples": "Bird point counts across land uses; plant quadrats along a grazing gradient.",
             "framing_hint": {"role": "method", "question_type": "distribution",
                              "design": "cross_sectional", "measure": "counts_description",
                              "unit": "area"}},
            {"name": "Camera trapping and occupancy modelling",
             "description": "Motion-triggered cameras that record animals, analysed with models that "
                            "allow for missed detections.",
             "why_it_matters": "Detects shy and nocturnal mammals; cameras can often be borrowed from "
                               "departments or projects.",
             "examples": "Occupancy of mammals in a forest; activity patterns of a carnivore.",
             "framing_hint": {"role": "method", "question_type": "distribution",
                              "design": "cross_sectional", "unit": "area"}},
            {"name": "Acoustic monitoring",
             "description": "Recording sounds to detect bats, birds, frogs or insects, analysed by ear "
                            "or with software.",
             "why_it_matters": "Low-cost recorders collect data for weeks without an observer, and AI "
                               "tools for call identification are improving.",
             "examples": "Bat activity across urban and rural sites; frog calling and rainfall.",
             "framing_hint": {"role": "method", "question_type": "distribution",
                              "design": "cross_sectional", "unit": "area"}},
            {"name": "Environmental DNA (eDNA)",
             "description": "Detecting species from DNA they leave in water, soil or air samples.",
             "why_it_matters": "Finds rare or hidden species without seeing them; needs a molecular "
                               "laboratory and careful control of contamination.",
             "examples": "Detecting a rare fish or amphibian from water samples; eDNA survey of pond "
                         "biodiversity.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Species distribution modelling",
             "description": "Models that predict where a species can live from its known records and "
                            "environmental layers.",
             "why_it_matters": "Cheap, uses free data, and builds computer and GIS skills; results guide "
                               "surveys and protection.",
             "examples": "Present and future habitat suitability of a threatened species; predicted "
                         "spread of an invasive plant.",
             "framing_hint": {"role": "method", "question_type": "prediction", "design": "modelling",
                              "measure": "risk_surface", "unit": "area"}},
            {"name": "Remote sensing and GIS",
             "description": "Using satellite images and maps to measure land cover, vegetation and "
                            "change over time.",
             "why_it_matters": "Covers large areas at low cost and pairs well with a smaller field "
                               "survey.",
             "examples": "Land-cover change around a wetland; vegetation index as a measure of "
                         "rangeland condition.",
             "framing_hint": {"role": "method", "question_type": "spatial",
                              "design": "spatial_analysis", "unit": "area"}},
            {"name": "Stable isotope analysis",
             "description": "Measuring natural carbon and nitrogen isotopes in tissue to study diet, "
                            "food webs and movement.",
             "why_it_matters": "Answers questions about what animals eat without watching them; samples "
                               "are usually sent to a specialised laboratory, which costs money.",
             "examples": "Diet of a fish or bird from tissue isotopes; food web structure in a lake.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "DNA barcoding",
             "description": "Identifying specimens from a short standard DNA sequence compared with "
                            "reference databases.",
             "why_it_matters": "Resolves hard identifications and can reveal mislabelled products in "
                               "markets.",
             "examples": "Barcoding fish sold in markets; identifying insect larvae or medicinal plant "
                         "material.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Population genetics with molecular markers",
             "description": "Using DNA markers to measure genetic diversity and connections between "
                            "populations.",
             "why_it_matters": "Shows whether fragmented populations are isolated and losing diversity; "
                               "needs laboratory work and budget.",
             "examples": "Genetic diversity of a fragmented plant population; gene flow between fish "
                         "populations in different rivers.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Controlled growth experiments",
             "description": "Growing plants or rearing animals under set treatments, such as salt, "
                            "drought, heat or a contaminant, in pots, greenhouses or growth rooms.",
             "why_it_matters": "Gives clear cause and effect answers with modest cost if facilities "
                               "exist.",
             "examples": "Effect of salinity on seedling growth of crop varieties; effect of a "
                         "pesticide on tadpole development.",
             "framing_hint": {"role": "method", "question_type": "causal_effect",
                              "design": "lab_experiment", "measure": "mean_difference"}},
            {"name": "Field experiments and mesocosms",
             "description": "Applying treatments in the field or in outdoor tanks and enclosures, such "
                            "as grazing exclosures or nutrient additions.",
             "why_it_matters": "Tests causes under realistic conditions; needs a secure site and enough "
                               "replicates.",
             "examples": "Plant recovery inside grazing exclosures; nutrient addition and algae in pond "
                         "mesocosms.",
             "framing_hint": {"role": "method", "question_type": "causal_effect",
                              "design": "field_experiment", "measure": "mean_difference",
                              "unit": "area"}},
            {"name": "Ethnobiological interviews",
             "description": "Structured interviews with local people about how they use and value "
                            "plants and animals, summarised with standard use indices.",
             "why_it_matters": "Cheap and common; worth doing only with a clear question, proper "
                               "sampling and voucher specimens.",
             "examples": "Medicinal plant use in a valley; local knowledge of fish species.",
             "framing_hint": {"role": "method", "question_type": "kap", "design": "cross_sectional",
                              "unit": "person"}},
        ],
        "cost": [
            {"name": "Valuation of ecosystem services",
             "description": "Putting a value on benefits from nature such as clean water, pollination, "
                            "flood control or recreation.",
             "why_it_matters": "Helps decision makers weigh nature against other land uses.",
             "examples": "Value of services from an urban wetland; benefits of a forest to nearby "
                         "villages.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Cost of crop pests and diseases",
             "description": "Yield losses and control costs caused by insect pests, weeds and plant "
                            "diseases.",
             "why_it_matters": "Gives pest control and research a reason in money that farmers and "
                               "agencies understand.",
             "examples": "Losses from fall armyworm in maize; cost of controlling an invasive weed on "
                         "farms.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Costs and benefits of restoration",
             "description": "Comparing the cost of restoring forests, rangelands or wetlands with the "
                            "benefits it brings.",
             "why_it_matters": "Restoration is a global priority, and sound economics shows where it "
                               "pays off.",
             "examples": "Cost-benefit of replanting a degraded slope; benefits of wetland restoration.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Economic value of pollination",
             "description": "The share of crop value that depends on animal pollinators.",
             "why_it_matters": "Links pollinator conservation directly to farm income.",
             "examples": "Yield of a fruit crop with and without insect visits; value of pollination to "
                         "local farms.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Losses from human-wildlife conflict",
             "description": "Crop and livestock losses to wild animals and the cost of preventing them.",
             "why_it_matters": "Shows the cost of conservation to local people and informs compensation "
                               "schemes.",
             "examples": "Household losses to wild boar or carnivores; cost of protective measures.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "cross_sectional", "unit": "household"}},
            {"name": "Willingness to pay for conservation",
             "description": "What people would pay to protect a species, park or wetland, measured with "
                            "survey methods such as contingent valuation.",
             "why_it_matters": "Tells managers whether entry fees or local funding could support "
                               "conservation.",
             "examples": "Willingness to pay for urban park or wetland conservation.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "cross_sectional", "unit": "person"}},
            {"name": "Income from wild products",
             "description": "Income households earn from wild plants, honey, fish, fuelwood and other "
                            "products.",
             "why_it_matters": "Shows how much people depend on nature, which matters for fair "
                               "conservation rules.",
             "examples": "Household income from medicinal plants or wild honey; value of fuelwood "
                         "collection.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "cross_sectional", "unit": "household"}},
            {"name": "Cost of invasive species control",
             "description": "Costs of removing or controlling invasive plants and animals, compared with "
                            "the damage they cause.",
             "why_it_matters": "Helps decide where control is worth the effort.",
             "examples": "Cost of clearing an invasive shrub compared with grazing land recovered.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Value of nature-based tourism",
             "description": "Spending by visitors to parks, wetlands and wildlife sites, measured with "
                            "methods such as the travel cost method.",
             "why_it_matters": "A reason in money for protecting sites, and a source of local income.",
             "examples": "Recreational value of a national park from visitor surveys.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "cross_sectional", "unit": "person"}},
        ],
        "priorities": [
            {"name": "Kunming-Montreal Global Biodiversity Framework targets for 2030",
             "description": "The global biodiversity agreement adopted under the Convention on "
                            "Biological Diversity, with goals and targets for 2030.",
             "why_it_matters": "Topics on protected areas, restoration, invasive species, pollution and "
                               "sustainable use link to its targets. Check which target your topic "
                               "serves.",
             "examples": "Any topic on habitat protection, restoration or invasive species.",
             "framing_hint": {"role": "context"}},
            {"name": "National biodiversity strategies and action plans",
             "description": "Each party's national plan for carrying out the Convention on Biological "
                            "Diversity.",
             "why_it_matters": "Gives an official reason for a topic. Check the current version for your "
                               "country and what it lists as gaps.",
             "examples": "A topic on a species group or habitat named in the national plan.",
             "framing_hint": {"role": "context"}},
            {"name": "Sustainable Development Goals on life on land and below water",
             "description": "The UN goals for land ecosystems and for oceans and aquatic life.",
             "why_it_matters": "Most ecology topics can be linked to them, which helps in proposals and "
                               "funding applications.",
             "examples": "Forest change, freshwater pollution or fisheries topics.",
             "framing_hint": {"role": "context"}},
            {"name": "Ramsar Convention on Wetlands",
             "description": "The international treaty on the conservation and wise use of wetlands, "
                            "under which countries designate Wetlands of International Importance.",
             "why_it_matters": "Research on listed wetlands supports their management. Check which "
                               "wetlands near you are listed.",
             "examples": "Waterbird counts or water quality at a listed wetland.",
             "framing_hint": {"role": "context"}},
            {"name": "CITES and wildlife trade controls",
             "description": "The Convention on International Trade in Endangered Species of Wild Fauna "
                            "and Flora, which controls trade in species listed in its appendices.",
             "why_it_matters": "Topics on trade in birds, reptiles, plants or animal parts link to it. "
                               "Check which appendix a species is in.",
             "examples": "Market surveys of traded turtles or birds; identification of traded products "
                         "by DNA barcoding.",
             "framing_hint": {"role": "context"}},
            {"name": "IUCN Red List and national red lists",
             "description": "Global and national assessments of extinction risk using standard "
                            "categories and criteria.",
             "why_it_matters": "Species listed as threatened or data deficient are clear candidates for "
                               "research.",
             "examples": "Distribution survey of a data-deficient species.",
             "framing_hint": {"role": "context"}},
            {"name": "Convention on Migratory Species",
             "description": "The Convention on the Conservation of Migratory Species of Wild Animals and "
                            "its agreements for groups such as waterbirds and raptors.",
             "why_it_matters": "Topics on migratory birds, bats or fish link to international action "
                               "plans.",
             "examples": "Stopover use of a wetland by migratory birds; threats along a flyway.",
             "framing_hint": {"role": "context"}},
            {"name": "UN Decade on Ecosystem Restoration",
             "description": "A global UN call to prevent, halt and reverse the degradation of "
                            "ecosystems.",
             "why_it_matters": "Restoration topics, from forests to wetlands, serve a stated global "
                               "priority.",
             "examples": "Success of a reforestation or rangeland restoration project.",
             "framing_hint": {"role": "context"}},
            {"name": "Land degradation neutrality under the desertification convention",
             "description": "The goal under the UN Convention to Combat Desertification of avoiding net "
                            "loss of healthy land.",
             "why_it_matters": "Topics on rangelands, soil, drylands and grazing link to it.",
             "examples": "Rangeland condition mapped from satellite imagery; soil change under grazing.",
             "framing_hint": {"role": "context"}},
            {"name": "National climate change policies and adaptation plans",
             "description": "National plans for adapting to climate change, many with sections on "
                            "forests, water and biodiversity.",
             "why_it_matters": "Topics on climate effects on species or crops can serve them. Check what "
                               "your country's plan actually says.",
             "examples": "Heat or drought tolerance of crops; climate-driven shifts in species ranges.",
             "framing_hint": {"role": "context"}},
            {"name": "IPBES assessments",
             "description": "Reports of the Intergovernmental Science-Policy Platform on Biodiversity "
                            "and Ecosystem Services on topics such as pollinators and invasive species.",
             "why_it_matters": "Summarise global knowledge and name research gaps a thesis can address.",
             "examples": "A pollinator or invasive species topic framed around gaps named in an "
                         "assessment.",
             "framing_hint": {"role": "context"}},
        ],
    },
}
