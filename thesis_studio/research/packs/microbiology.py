"""Field pack: microbiology and molecular biology."""

PACK = {
    "key": "microbiology",
    "label": "Microbiology and molecular biology",
    "covers": "Microbiology, molecular biology, genetics, immunology and antimicrobial resistance",
    "intro": "For students who work with microbes, genes or immune responses in the laboratory or on "
             "computers: what organisms are present, how they cause harm or resist treatment, how to detect "
             "them, and how they can be put to use.",
    "map": {
        "title": "Organism group x application",
        "intro": "Groups of organisms and molecular topics (rows) crossed with the areas where they matter "
                 "(columns). For each cell, check how much has already been published, where samples or "
                 "isolates would come from, and which tests you could afford, then mark it.",
        "rows_label": "Organism group",
        "columns_label": "Application area",
        "columns": [
            {"key": "clinical", "code": "C", "label": "Clinical",
             "definition": "Infections and carriage in people and animals, including hospital and "
                           "veterinary samples.",
             "cost_note": "Culture, identification and disk diffusion are cheap and widely available; PCR "
                          "adds moderate cost; sequencing and BSL-3 organisms are costly or out of reach. "
                          "Human samples need ethics approval."},
            {"key": "food", "code": "F", "label": "Food and dairy",
             "definition": "Microbes in milk, meat, eggs, produce and processed or fermented foods.",
             "cost_note": "Samples are easy to buy and culture-based testing is cheap; PCR confirmation is "
                          "moderate; mycotoxin and toxin assays need kits or instruments that can be "
                          "costly."},
            {"key": "environmental", "code": "E", "label": "Environmental",
             "definition": "Microbes and genes in water, wastewater, soil, air and surfaces.",
             "cost_note": "Water and soil samples cost little to collect and indicator tests are cheap; "
                          "qPCR panels and metagenomic sequencing are costly."},
            {"key": "agricultural", "code": "A", "label": "Agricultural",
             "definition": "Plant pathogens and beneficial microbes, and microbes in livestock "
                           "production.",
             "cost_note": "Samples come from farms and research stations at low cost; greenhouse or field "
                          "trials need a full growing season; molecular typing adds cost."},
            {"key": "industrial", "code": "I", "label": "Industrial and biotechnological",
             "definition": "Microbes, enzymes, antibodies and genetic tools used to make products or "
                           "solve problems.",
             "cost_note": "Screening isolates and small-scale fermentation are cheap to moderate; "
                          "purification, cloning and scale-up need equipment and consumables that can be "
                          "costly."},
        ],
        "rows": [
            {"code": "BAC", "name": "Bacteria"},
            {"code": "VIR", "name": "Viruses and bacteriophages"},
            {"code": "FUN", "name": "Fungi and yeasts"},
            {"code": "PAR", "name": "Parasites and protozoa"},
            {"code": "MICB", "name": "Microbial communities and microbiome"},
            {"code": "IMM", "name": "Host immune response"},
            {"code": "GENE", "name": "Genes and mobile elements"},
        ],
        "cells": {
            "BAC-C": "MRSA in hospitals and the community; carbapenem-resistant Klebsiella pneumoniae; "
                     "Staphylococcus aureus in bovine mastitis",
            "BAC-F": "ESBL-producing E. coli in poultry meat; Listeria monocytogenes in raw milk and soft "
                     "cheese; Salmonella on eggs",
            "BAC-E": "Resistant E. coli and Enterococcus in hospital wastewater; faecal indicator bacteria "
                     "in drinking water; Vibrio cholerae in surface water",
            "BAC-A": "Plant growth-promoting rhizobacteria; Xanthomonas and Pseudomonas plant pathogens; "
                     "Pasteurella multocida and Mycoplasma in livestock and poultry",
            "BAC-I": "Lactic acid bacteria and Bacillus as probiotics; bacterial amylases and proteases; "
                     "bacteriocins as food preservatives",
            "VIR-C": "Hepatitis B and C genotypes; dengue virus serotypes; Newcastle disease and avian "
                     "influenza viruses in poultry",
            "VIR-F": "Norovirus and hepatitis A and E viruses on produce and shellfish; bacteriophages "
                     "against Salmonella on meat",
            "VIR-E": "Wastewater surveillance for poliovirus and SARS-CoV-2; enteric viruses in irrigation "
                     "water; phages in sewage",
            "VIR-A": "Cotton leaf curl virus and other begomoviruses; foot-and-mouth disease and lumpy skin "
                     "disease viruses in cattle",
            "VIR-I": "Phages for therapy against resistant bacteria; viral vectors and vaccine strains; "
                     "phage display",
            "FUN-C": "Candida auris and azole-resistant Candida; dermatophytes; Aspergillus and "
                     "Cryptococcus in vulnerable patients",
            "FUN-F": "Aflatoxin-producing Aspergillus flavus in stored grain and feed; spoilage yeasts and "
                     "moulds in dairy products",
            "FUN-E": "Airborne fungal spores in hospital wards; azole-resistant Aspergillus fumigatus in "
                     "soil; fungi that degrade plastics or pesticides",
            "FUN-A": "Wheat rust and rice blast; Fusarium wilt; mycorrhizal fungi and Trichoderma as "
                     "biocontrol agents",
            "FUN-I": "Saccharomyces strains for fermentation and baking; fungal cellulases; antimicrobial "
                     "compounds from fungi",
            "PAR-C": "Leishmania species and drug response; Plasmodium and antimalarial resistance markers; "
                     "Toxoplasma gondii; Giardia and Cryptosporidium in children",
            "PAR-F": "Toxoplasma and Sarcocystis in meat; Cryptosporidium and Giardia on raw vegetables",
            "PAR-E": "Cryptosporidium and Giardia in drinking water and wastewater; free-living amoebae "
                     "such as Acanthamoeba in water tanks",
            "PAR-A": "Theileria and Babesia in cattle; Eimeria in broiler poultry; anthelmintic resistance "
                     "in Haemonchus contortus of sheep and goats",
            "PAR-I": "Recombinant parasite antigens for diagnostic kits and vaccines; screening plant "
                     "extracts against parasites in vitro",
            "MICB-C": "Gut microbiome after antibiotic treatment; oral and vaginal microbiome; biofilms on "
                      "catheters and implants",
            "MICB-F": "Microbial communities of traditional fermented foods such as yoghurt and pickles; "
                      "starter cultures; spoilage communities",
            "MICB-E": "Soil and activated sludge communities; the resistome of rivers and sediments",
            "MICB-A": "Rhizosphere microbiome of crops; rumen microbiome and feed efficiency; chicken gut "
                      "microbiota and feed additives",
            "MICB-I": "Microbial consortia for bioremediation and biogas; enrichment of dye or hydrocarbon "
                      "degraders",
            "IMM-C": "Cytokine responses in tuberculosis or dengue; antibody response after vaccination; "
                     "immune markers in sepsis",
            "IMM-F": "Immune effects of probiotics and fermented milk; allergenic food proteins; colostrum "
                     "quality and passive immunity in calves",
            "IMM-E": "Allergic sensitisation to fungal spores and endotoxin; immune markers in fish from "
                     "polluted water",
            "IMM-A": "Vaccine responses in poultry and cattle; maternal antibodies interfering with "
                     "vaccination; plant immune responses to pathogens",
            "IMM-I": "Polyclonal and monoclonal antibody production; IgY from egg yolk; ELISA development; "
                     "vaccine adjuvants",
            "GENE-C": "Carbapenemase genes such as blaNDM and blaKPC; mecA in staphylococci; mcr colistin "
                      "resistance genes; virulence genes",
            "GENE-F": "ESBL genes such as blaCTX-M in food isolates; mcr genes in poultry meat; plasmid "
                      "transfer from food bacteria to gut bacteria",
            "GENE-E": "Resistance genes in wastewater and rivers; class one integrons as pollution markers; "
                      "gene transfer in biofilms",
            "GENE-A": "Resistance genes in manure and manured soil; plasmids of plant pathogens; genetic "
                      "markers of disease resistance in livestock",
            "GENE-I": "CRISPR-Cas tools; cloning and expressing microbial genes; plasmid vectors; gene "
                      "editing of industrial strains",
        },
    },
    "lenses": {
        "causes": {
            "label": "Drivers and exposures",
            "question": "What drives infection, resistance or microbial change?",
            "description": "Pressures and processes rather than the organisms themselves: antibiotic use, "
                           "hygiene, biocides, climate, biofilms and horizontal gene transfer. Topics here "
                           "usually ask whether an exposure changes an organism or an outcome.",
        },
        "groups": {
            "label": "Organisms, hosts and settings",
            "question": "Which organisms, hosts or sample sources are most affected or most studied?",
            "description": "The isolates, hosts and sample sources a laboratory thesis is built on: "
                           "patients, animals, foods, water, soil and strain collections. Topics here "
                           "describe what is present in a source or how a group of isolates behaves.",
        },
        "health_system": {
            "label": "Laboratories and practice",
            "question": "Do the laboratories and practices that detect and control microbes work well?",
            "description": "Diagnostic laboratories, biosafety, quality control, culture collections, "
                           "infection control and industry testing. Topics here evaluate how well a "
                           "laboratory or practice does its job.",
        },
        "data": {
            "label": "Data and collections",
            "question": "What sequences, records or strain collections already exist?",
            "description": "Public genome databases, surveillance and laboratory records, and culture "
                           "collections. Public sequence data are free, but check the metadata before "
                           "you rely on them; laboratory records need permission.",
        },
        "methods": {
            "label": "Methods and technologies",
            "question": "What laboratory or computational method could add something new?",
            "description": "Culture, molecular, sequencing and computational methods. A familiar question "
                           "answered with a better method can be a real contribution, and the method "
                           "itself is a skill for a PhD.",
        },
        "cost": {
            "label": "Cost and value",
            "question": "What does it cost, and is a better test or control worth it?",
            "description": "The money side of microbiology: the cost of resistance, the cost of each "
                           "laboratory test, and whether rapid diagnostics or new products are worth "
                           "their price.",
        },
        "priorities": {
            "label": "Priority lists and policy",
            "question": "What do international bodies and national plans say is urgent?",
            "description": "Priority pathogen lists, action plans on antimicrobial resistance and related "
                           "strategies. A topic that serves a stated priority is easier to justify, fund "
                           "and publish. Check each list's current version and what it actually says.",
        },
    },
    "lens_items": {
        "causes": [
            {"name": "Antibiotic use in people and animals",
             "description": "How antibiotics are prescribed, sold and used in hospitals, communities and "
                            "farms, including use without a prescription.",
             "why_it_matters": "Use of antibiotics selects for resistant bacteria; linking use to resistance "
                               "in isolates is central to AMR research.",
             "examples": "Antibiotic use on broiler farms and resistance in E. coli from the same farms; "
                         "prior antibiotic use and carriage of resistant bacteria in patients.",
             "framing_hint": {"role": "exposure", "question_type": "risk_factors"}},
            {"name": "Low antibiotic concentrations and residues",
             "description": "Antibiotic levels below the amount that kills bacteria, as found in residues "
                            "in food, manure and wastewater.",
             "why_it_matters": "Low concentrations can still select for resistance and change bacterial "
                               "behaviour, and this can be tested in the laboratory.",
             "examples": "Effect of sub-inhibitory antibiotic exposure on biofilm formation; selection of "
                         "resistant mutants at low concentrations.",
             "framing_hint": {"role": "exposure", "question_type": "causal_effect", "design": "lab_experiment",
                              "unit": "sample_isolate"}},
            {"name": "Biocides, disinfectants and heavy metals",
             "description": "Disinfectants, antiseptics and metals such as copper and zinc used in "
                            "hospitals, farms and feed.",
             "why_it_matters": "They can co-select for antibiotic resistance because resistance genes are "
                               "often carried together on the same mobile elements.",
             "examples": "Disinfectant tolerance of hospital isolates; zinc or copper exposure and "
                         "resistance in farm bacteria.",
             "framing_hint": {"role": "exposure", "question_type": "causal_effect", "design": "lab_experiment",
                              "unit": "sample_isolate"}},
            {"name": "Horizontal gene transfer",
             "description": "Movement of genes between bacteria by conjugation, transformation or "
                            "transduction, often on plasmids.",
             "why_it_matters": "It lets resistance and virulence genes spread between strains and species, "
                               "including from animal or food bacteria to human ones.",
             "examples": "Conjugation experiments with ESBL plasmids from poultry isolates; transfer "
                         "frequency under different conditions.",
             "framing_hint": {"role": "exposure", "question_type": "characterisation",
                              "design": "lab_experiment", "unit": "sample_isolate"}},
            {"name": "Biofilm formation",
             "description": "Communities of microbes attached to surfaces such as catheters, pipes, food "
                            "equipment and teeth.",
             "why_it_matters": "Biofilms protect microbes from antibiotics, disinfectants and the immune "
                               "system, so they are hard to remove.",
             "examples": "Biofilm-forming ability of clinical or food isolates and its link to "
                         "resistance; biofilms on milking equipment.",
             "framing_hint": {"role": "exposure", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Hygiene, sanitation and water quality",
             "description": "Faecal contamination of hands, food, water and surfaces where sanitation is "
                            "poor.",
             "why_it_matters": "A main route for enteric bacteria, viruses and parasites, and for "
                               "resistant bacteria, to reach people and animals.",
             "examples": "Faecal indicator bacteria in drinking water by source; hand hygiene and "
                         "contamination of ready-to-eat food.",
             "framing_hint": {"role": "exposure", "question_type": "risk_factors", "design": "cross_sectional",
                              "unit": "sample_isolate"}},
            {"name": "Hospital environment and infection control lapses",
             "description": "Surfaces, equipment, hands and water systems in hospitals that harbour "
                            "pathogens.",
             "why_it_matters": "Environmental reservoirs can sustain transmission of resistant bacteria and "
                               "fungi between patients.",
             "examples": "Resistant Acinetobacter or Klebsiella on surfaces of intensive care units; "
                         "contamination of hospital sinks.",
             "framing_hint": {"role": "exposure", "question_type": "prevalence", "design": "cross_sectional",
                              "unit": "sample_isolate"}},
            {"name": "Food handling, storage and the cold chain",
             "description": "Temperature, time and handling between production and eating, from milking "
                            "to street vending.",
             "why_it_matters": "Poor storage lets pathogens and spoilage organisms multiply and lets moulds "
                               "produce mycotoxins.",
             "examples": "Bacterial counts in milk along the supply chain; storage conditions and mould "
                         "growth in grain.",
             "framing_hint": {"role": "exposure", "question_type": "risk_factors"}},
            {"name": "Climate, temperature and humidity",
             "description": "Weather, season and climate as influences on microbial growth, survival and "
                            "spread.",
             "why_it_matters": "Heat and humidity favour fungal growth and some water-borne and food-borne "
                               "pathogens; climate change may shift these patterns.",
             "examples": "Seasonal variation in Vibrio or E. coli in surface water; humidity and aflatoxin "
                         "contamination of stored feed.",
             "framing_hint": {"role": "exposure", "question_type": "risk_factors"}},
            {"name": "Wastewater and manure reaching soil and crops",
             "description": "Sewage, hospital effluent and animal manure used for irrigation or spread on "
                            "fields.",
             "why_it_matters": "Carries resistant bacteria and resistance genes into soil, crops and water, "
                               "a key One Health pathway.",
             "examples": "Resistant E. coli on wastewater-irrigated vegetables; resistance genes in manured "
                         "versus unmanured soil.",
             "framing_hint": {"role": "exposure", "question_type": "prevalence", "design": "cross_sectional",
                              "unit": "sample_isolate"}},
            {"name": "Mutations under treatment pressure",
             "description": "Point mutations that arise and are selected during treatment, in bacteria, "
                            "fungi, viruses or parasites.",
             "why_it_matters": "Explains treatment failure and can be detected with targeted PCR or "
                               "sequencing.",
             "examples": "Mutations in gyrA and parC in fluoroquinolone-resistant Salmonella; azole "
                         "resistance mutations in Candida.",
             "framing_hint": {"role": "exposure", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Host factors that shape infection",
             "description": "Age, nutrition, immune status, co-infection and vaccination history of the "
                            "host.",
             "why_it_matters": "The same organism can cause mild or severe disease depending on the host; "
                               "host factors explain much of that difference.",
             "examples": "Immune status and fungal infection in hospital patients; vaccination history "
                         "and antibody levels in poultry flocks.",
             "framing_hint": {"role": "exposure", "question_type": "risk_factors"}},
        ],
        "groups": [
            {"name": "Clinical isolates from hospital patients",
             "description": "Bacteria, fungi and other organisms recovered from blood, urine, wound and "
                            "respiratory samples.",
             "why_it_matters": "They show which resistant organisms reach patients and guide treatment "
                               "choices.",
             "examples": "Resistance profiles of Klebsiella from bloodstream infections; carbapenemase "
                         "genes in urinary E. coli.",
             "framing_hint": {"role": "population", "question_type": "prevalence", "design": "cross_sectional",
                              "measure": "proportion_resistant", "unit": "sample_isolate"}},
            {"name": "Newborns and young children",
             "description": "Neonates in nurseries and children with diarrhoea, sepsis or respiratory "
                            "infection.",
             "why_it_matters": "They are highly vulnerable, and resistant infections leave few treatment "
                               "options.",
             "examples": "Organisms and resistance in neonatal sepsis; enteric pathogens in children with "
                         "diarrhoea.",
             "framing_hint": {"role": "population", "unit": "sample_isolate"}},
            {"name": "Immunocompromised patients",
             "description": "People with cancer, transplants, HIV, diabetes or long stays in intensive "
                            "care.",
             "why_it_matters": "They are at risk from opportunistic fungi and bacteria that rarely harm "
                               "healthy people.",
             "examples": "Candida species and antifungal susceptibility in intensive care patients; "
                         "Aspergillus in patients with blood cancers.",
             "framing_hint": {"role": "population", "unit": "sample_isolate"}},
            {"name": "Carriers among healthcare and farm workers",
             "description": "Healthy people who carry organisms such as MRSA or ESBL-producing bacteria "
                            "without illness.",
             "why_it_matters": "Carriers can move resistant bacteria between animals, patients and the "
                               "community.",
             "examples": "Nasal carriage of MRSA in hospital staff or pig and poultry workers; gut carriage "
                         "of ESBL E. coli in farm workers.",
             "framing_hint": {"role": "population", "question_type": "prevalence", "design": "cross_sectional",
                              "unit": "person"}},
            {"name": "Food-producing animals",
             "description": "Poultry, cattle, buffaloes, sheep, goats and fish raised for food.",
             "why_it_matters": "A large reservoir of zoonotic and resistant bacteria linked to food and the "
                               "environment.",
             "examples": "Resistant E. coli in broiler faeces; Staphylococcus aureus from mastitis milk; "
                         "Aeromonas in farmed fish.",
             "framing_hint": {"role": "population", "unit": "sample_isolate"}},
            {"name": "Companion animals and their owners",
             "description": "Dogs, cats and other pets, and the people who live with them.",
             "why_it_matters": "Close contact allows resistant bacteria and fungi to pass between pets and "
                               "people; they are less studied than farm animals.",
             "examples": "ESBL E. coli or MRSA in dogs and their owners; dermatophytes in cats.",
             "framing_hint": {"role": "population", "unit": "sample_isolate"}},
            {"name": "Foods of animal origin",
             "description": "Milk, meat, eggs and dairy products sold through formal and informal markets.",
             "why_it_matters": "A direct route for food-borne and resistant bacteria to reach consumers.",
             "examples": "Listeria and Salmonella in raw milk and cheese; ESBL E. coli on retail chicken.",
             "framing_hint": {"role": "population", "question_type": "prevalence", "design": "cross_sectional",
                              "unit": "sample_isolate"}},
            {"name": "Fresh produce and street food",
             "description": "Vegetables, fruit, salads and ready-to-eat food sold by vendors.",
             "why_it_matters": "Often eaten raw or without further cooking, so contamination reaches people "
                               "directly.",
             "examples": "E. coli and parasites on salad vegetables; Bacillus cereus in street-vended rice.",
             "framing_hint": {"role": "population", "question_type": "prevalence", "design": "cross_sectional",
                              "unit": "sample_isolate"}},
            {"name": "Water sources",
             "description": "Drinking water, wells, storage tanks, rivers, canals and wastewater.",
             "why_it_matters": "Water spreads enteric pathogens and resistance genes and is cheap to sample.",
             "examples": "Coliforms and E. coli in household water; resistance genes upstream and "
                         "downstream of a hospital outfall.",
             "framing_hint": {"role": "population", "unit": "sample_isolate"}},
            {"name": "Soil, rhizosphere and crops",
             "description": "Agricultural soils, the zone around plant roots, and plant tissues.",
             "why_it_matters": "Home to plant pathogens, beneficial microbes and a large pool of resistance "
                               "genes.",
             "examples": "Plant growth-promoting bacteria from crop roots; Fusarium in diseased plants.",
             "framing_hint": {"role": "population", "unit": "sample_isolate"}},
            {"name": "Flies, rodents and wild birds",
             "description": "Animals that move between waste, farms, food and homes.",
             "why_it_matters": "They can carry pathogens and resistant bacteria between settings and are "
                               "rarely sampled.",
             "examples": "Resistant bacteria carried by houseflies near poultry farms or hospitals; "
                         "Salmonella in rodents at food markets.",
             "framing_hint": {"role": "population", "unit": "sample_isolate"}},
            {"name": "Useful microbes and culture collection strains",
             "description": "Isolates with industrial, agricultural or probiotic potential, from nature or "
                            "from existing collections.",
             "why_it_matters": "Local isolates may suit local conditions better than imported strains.",
             "examples": "Lactic acid bacteria from traditional fermented foods; enzyme-producing Bacillus "
                         "from soil.",
             "framing_hint": {"role": "population", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
        ],
        "health_system": [
            {"name": "Hospital diagnostic microbiology laboratories",
             "description": "Laboratories that culture clinical samples, identify organisms and test "
                            "susceptibility.",
             "why_it_matters": "Treatment and surveillance both depend on their results being correct and "
                               "on time.",
             "examples": "Turnaround time of blood culture results; contamination of blood cultures by "
                         "ward.",
             "framing_hint": {"role": "setting", "design": "records_analysis", "unit": "record"}},
            {"name": "Susceptibility testing standards and breakpoints",
             "description": "How laboratories follow CLSI or EUCAST methods and interpret results against "
                            "breakpoints.",
             "why_it_matters": "Different methods or outdated breakpoints can give different answers for "
                               "the same isolate.",
             "examples": "Agreement between disk diffusion and broth microdilution; effect of breakpoint "
                         "updates on reported resistance.",
             "framing_hint": {"role": "setting", "question_type": "diagnostic", "design": "diagnostic_accuracy",
                              "measure": "agreement", "unit": "sample_isolate"}},
            {"name": "Hospital infection prevention and control",
             "description": "Hand hygiene, cleaning, isolation and screening that stop infections spreading "
                            "in hospitals.",
             "why_it_matters": "Good practice prevents spread of resistant organisms; laboratory sampling "
                               "can show whether it works.",
             "examples": "Surface contamination before and after cleaning; hand hygiene compliance and "
                         "hand cultures.",
             "framing_hint": {"role": "setting", "question_type": "intervention",
                              "design": "quasi_experimental"}},
            {"name": "Antimicrobial stewardship",
             "description": "Programmes that guide which antibiotics are prescribed, at what dose and for "
                            "how long.",
             "why_it_matters": "A main lever for slowing resistance; laboratory results drive good "
                               "stewardship.",
             "examples": "Antibiotic prescribing against culture results in hospital records; use of "
                         "antibiograms by prescribers.",
             "framing_hint": {"role": "setting", "design": "records_analysis", "unit": "record"}},
            {"name": "Laboratory biosafety and biosecurity",
             "description": "Containment levels, safety cabinets, protective equipment, waste handling and "
                            "control of dangerous organisms.",
             "why_it_matters": "Protects staff and the public, and decides which organisms a student can "
                               "safely work with.",
             "examples": "Biosafety practices across teaching and diagnostic laboratories; laboratory "
                         "waste disposal.",
             "framing_hint": {"role": "setting", "design": "cross_sectional"}},
            {"name": "Quality control and external quality assessment",
             "description": "Reference strains, internal controls and proficiency testing schemes that "
                            "check laboratory accuracy.",
             "why_it_matters": "Without quality control, reported resistance and identification may not be "
                               "reliable.",
             "examples": "Use of reference strains in local laboratories; performance in a proficiency "
                         "panel.",
             "framing_hint": {"role": "setting"}},
            {"name": "Culture collections and biobanks",
             "description": "Facilities that preserve, authenticate and share microbial strains and "
                            "samples.",
             "why_it_matters": "Well-kept collections let later studies reuse isolates and save new "
                               "sampling costs.",
             "examples": "Viability and purity of stored isolates; building a characterised collection "
                         "of local isolates.",
             "framing_hint": {"role": "setting", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Veterinary diagnostic laboratories",
             "description": "Laboratories that test samples from animals for disease and resistance.",
             "why_it_matters": "The animal side of One Health surveillance; their records and isolates are "
                               "often unused.",
             "examples": "Resistance trends in mastitis isolates; use of culture before treatment in "
                         "veterinary practice.",
             "framing_hint": {"role": "setting"}},
            {"name": "Food and dairy testing laboratories",
             "description": "Industry and regulatory laboratories that check food for pathogens, hygiene "
                            "indicators and toxins.",
             "why_it_matters": "Their methods decide whether contaminated food is detected before sale.",
             "examples": "Comparing rapid and standard methods for Salmonella in food; microbial quality "
                         "checks at milk collection centres.",
             "framing_hint": {"role": "setting"}},
            {"name": "Water testing and treatment",
             "description": "Monitoring and treatment of drinking water, including chlorination and "
                            "filtration.",
             "why_it_matters": "Treatment failures cause outbreaks; testing shows whether treatment works.",
             "examples": "Residual chlorine and bacterial quality in a supply network; household filter "
                         "performance.",
             "framing_hint": {"role": "setting"}},
            {"name": "AMR surveillance networks and reference laboratories",
             "description": "National and regional laboratories that collect, confirm and report "
                            "resistance data.",
             "why_it_matters": "Their data feed national and global reports; gaps in coverage or quality "
                               "affect every estimate.",
             "examples": "Completeness of data sent to a surveillance network; confirmation of unusual "
                         "resistance by a reference laboratory.",
             "framing_hint": {"role": "setting", "design": "records_analysis", "unit": "record"}},
            {"name": "Pharmaceutical and industrial quality control",
             "description": "Sterility testing, microbial limit tests and contamination control in "
                            "medicine, cosmetic and food factories.",
             "why_it_matters": "Contaminated products can harm many people; industry needs trained "
                               "microbiologists.",
             "examples": "Microbial contamination of non-sterile medicines or cosmetics; environmental "
                         "monitoring in clean rooms.",
             "framing_hint": {"role": "setting"}},
        ],
        "data": [
            {"name": "NCBI GenBank and the Sequence Read Archive",
             "description": "Public collections of gene sequences, genomes and raw sequencing reads.",
             "why_it_matters": "Free and huge; a whole thesis can analyse existing genomes without any "
                               "laboratory work.",
             "examples": "Resistance genes in public genomes of an organism from your region; phylogeny of "
                         "a virus from public sequences.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "NCBI Pathogen Detection",
             "description": "A public system that groups bacterial genomes from food, environment and "
                            "patients and lists their resistance genes.",
             "why_it_matters": "Links isolates from different sources and countries, useful for One Health "
                               "questions.",
             "examples": "Resistance genes in Salmonella genomes by source; clusters linking food and "
                         "human isolates.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "European Nucleotide Archive",
             "description": "The European member of the international sequence database collaboration, "
                            "sharing data with NCBI and DDBJ.",
             "why_it_matters": "Offers different search and download tools, and some studies deposit "
                               "metadata more fully here.",
             "examples": "Retrieving all genomes of a species with location and host metadata.",
             "framing_hint": {"role": "data", "design": "computational_analysis"}},
            {"name": "Resistance gene databases",
             "description": "Curated databases such as CARD, ResFinder and AMRFinderPlus that identify "
                            "resistance genes and mutations in sequences.",
             "why_it_matters": "Standard references for finding resistance genes; results differ between "
                               "databases, which is itself a question.",
             "examples": "Comparing resistance gene calls from different databases on the same genomes.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "Typing databases such as PubMLST and EnteroBase",
             "description": "Databases of sequence types and genomes used to classify strains.",
             "why_it_matters": "Let you place your isolates among strains reported elsewhere.",
             "examples": "Sequence types of local isolates compared with global lineages.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "Microbiome and metagenome datasets",
             "description": "Public microbiome data, for example in MGnify and the Sequence Read Archive.",
             "why_it_matters": "Re-analysing existing community data is cheap and can answer new "
                               "questions.",
             "examples": "Resistome of wastewater from public metagenomes; gut microbiome differences in "
                         "published datasets.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "Protein and epitope databases",
             "description": "UniProt, the Protein Data Bank and the Immune Epitope Database.",
             "why_it_matters": "Support work on protein structure, drug targets and vaccine candidates "
                               "with free computer tools.",
             "examples": "Predicting epitopes of a pathogen protein for vaccine design; modelling a "
                         "resistance enzyme.",
             "framing_hint": {"role": "data", "question_type": "prediction", "design": "computational_analysis"}},
            {"name": "Hospital laboratory susceptibility records",
             "description": "Culture and susceptibility results stored by hospital laboratories, sometimes "
                            "in WHONET.",
             "why_it_matters": "Years of results may already exist; analysing them needs permission and "
                               "ethics approval but no new samples.",
             "examples": "Trends in resistance of key pathogens over several years; a hospital "
                         "antibiogram.",
             "framing_hint": {"role": "data", "question_type": "distribution", "design": "records_analysis",
                              "measure": "proportion_resistant", "unit": "record"}},
            {"name": "Global AMR surveillance reports",
             "description": "Reports and dashboards from WHO GLASS and other surveillance systems.",
             "why_it_matters": "Show what each country reports and where data are missing.",
             "examples": "Comparing published local resistance studies with nationally reported data.",
             "framing_hint": {"role": "data", "design": "records_analysis", "unit": "record"}},
            {"name": "Culture collections and strain catalogues",
             "description": "Reference and type strains from collections such as ATCC and DSMZ, and "
                            "national or university collections.",
             "why_it_matters": "Reference strains are needed for quality control and comparison; local "
                               "collections may hold uncharacterised isolates.",
             "examples": "Characterising stored isolates from earlier projects; testing a new assay on "
                         "reference strains.",
             "framing_hint": {"role": "data"}},
            {"name": "Published studies for review and meta-analysis",
             "description": "All published studies on one question, found and combined by a protocol.",
             "why_it_matters": "Feasible with no budget, and a careful review can be the first of its kind "
                               "for a region or organism.",
             "examples": "Pooled proportion of carbapenem resistance in a pathogen; systematic review of "
                         "resistance genes in food animals.",
             "framing_hint": {"role": "data", "question_type": "review", "design": "systematic_review",
                              "measure": "pooled_estimate"}},
        ],
        "methods": [
            {"name": "Culture, identification and susceptibility testing",
             "description": "Isolating organisms on selective media, identifying them biochemically, and "
                            "testing susceptibility by disk diffusion or MIC.",
             "why_it_matters": "Cheap and widely available; the base of most laboratory theses and needed "
                               "before most molecular work.",
             "examples": "Resistance profiles of E. coli from retail meat; MIC of colistin in Klebsiella.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "measure": "proportion_resistant",
                              "unit": "sample_isolate"}},
            {"name": "PCR and real-time PCR",
             "description": "Amplifying specific genes to detect organisms, resistance genes or virulence "
                            "genes, with qPCR measuring the amount.",
             "why_it_matters": "Adds a molecular layer to culture work at moderate cost.",
             "examples": "Detection of blaCTX-M and blaNDM in isolates; qPCR of resistance genes in "
                         "wastewater.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "MALDI-TOF identification",
             "description": "Identifying microbes from their protein profile using mass spectrometry.",
             "why_it_matters": "Fast and accurate where available; comparing it with conventional "
                               "identification is a useful study.",
             "examples": "Agreement of MALDI-TOF with biochemical identification for a group of organisms.",
             "framing_hint": {"role": "method", "question_type": "diagnostic", "design": "diagnostic_accuracy",
                              "measure": "agreement", "unit": "sample_isolate"}},
            {"name": "Molecular typing",
             "description": "Methods such as MLST, spa typing, PFGE and rep-PCR that tell strains of one "
                            "species apart.",
             "why_it_matters": "Shows whether isolates from different sources are related, which supports "
                               "transmission questions.",
             "examples": "Relatedness of MRSA from patients and staff; typing E. coli from animals and "
                         "people.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Whole-genome sequencing",
             "description": "Sequencing the full genome of an isolate to find resistance and virulence "
                            "genes, plasmids and relatedness.",
             "why_it_matters": "The most complete picture of an isolate; costly, so often limited to a "
                               "selected subset.",
             "examples": "Genomes of carbapenem-resistant isolates; plasmid content of ESBL E. coli.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Metagenomics and amplicon sequencing",
             "description": "Sequencing DNA from a whole sample to describe its community or its "
                            "resistance genes without culture.",
             "why_it_matters": "Captures organisms that cannot be cultured; costly and needs "
                               "bioinformatics support.",
             "examples": "Bacterial communities of fermented foods; resistome of hospital wastewater.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Bioinformatics pipelines",
             "description": "Workflows for assembling genomes, finding genes, building phylogenies and "
                            "comparing sequences.",
             "why_it_matters": "Needs only a computer and free software; a strong skill for further study.",
             "examples": "Pan-genome analysis of a pathogen from public genomes; phylogeny of local virus "
                         "sequences.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "Machine learning on genomes",
             "description": "Models that predict traits such as resistance from genome sequences.",
             "why_it_matters": "Combines AI with microbiology and can use public data only.",
             "examples": "Predicting resistance phenotype from genomes and testing how well the model "
                         "performs.",
             "framing_hint": {"role": "method", "question_type": "prediction", "design": "computational_analysis",
                              "measure": "discrimination_calibration"}},
            {"name": "Biofilm assays",
             "description": "Measuring biofilm formation with microtitre plate staining, Congo red agar or "
                            "microscopy.",
             "why_it_matters": "Cheap, standard assays that link isolate behaviour to persistence and "
                               "resistance.",
             "examples": "Biofilm formation of clinical or food isolates; effect of a compound on biofilm.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Testing new antimicrobial agents",
             "description": "Testing plant extracts, nanoparticles, phages or probiotics against "
                            "organisms in the laboratory.",
             "why_it_matters": "Popular and affordable; worth doing only with proper controls, standard "
                               "methods and resistant test strains.",
             "examples": "MIC of a plant extract against resistant isolates; phage lysis of resistant "
                         "Salmonella.",
             "framing_hint": {"role": "method", "question_type": "causal_effect", "design": "lab_experiment",
                              "unit": "sample_isolate"}},
            {"name": "CRISPR-based and isothermal detection",
             "description": "New rapid tests that use CRISPR-Cas enzymes or isothermal amplification such "
                            "as LAMP.",
             "why_it_matters": "Could bring molecular testing to settings without PCR machines; developing "
                               "and validating one is a method contribution.",
             "examples": "A LAMP assay for a resistance gene compared with PCR; a CRISPR test for a "
                         "pathogen in milk.",
             "framing_hint": {"role": "method", "question_type": "method_development",
                              "design": "lab_experiment", "measure": "sensitivity_specificity",
                              "unit": "sample_isolate"}},
            {"name": "Immunoassays and serology",
             "description": "ELISA, lateral flow and other antibody or antigen tests, including developing "
                            "new ones.",
             "why_it_matters": "Measure immune responses and support cheap diagnostics and vaccine studies.",
             "examples": "Developing an ELISA with a recombinant antigen; antibody response after "
                         "vaccination in poultry.",
             "framing_hint": {"role": "method", "question_type": "method_development",
                              "design": "lab_experiment", "measure": "sensitivity_specificity"}},
        ],
        "cost": [
            {"name": "Cost of antimicrobial resistance in hospitals",
             "description": "Extra stay, costlier drugs and extra tests for patients with resistant "
                            "infections.",
             "why_it_matters": "Puts resistance in terms that hospital managers and policy makers use.",
             "examples": "Cost of treating resistant versus susceptible infections from hospital records.",
             "framing_hint": {"role": "economic", "question_type": "economic", "design": "economic_evaluation",
                              "measure": "cost"}},
            {"name": "Cost-effectiveness of rapid diagnostics",
             "description": "Whether faster tests such as PCR or MALDI-TOF save enough through better "
                            "treatment to justify their price.",
             "why_it_matters": "Helps laboratories decide which new tests to adopt.",
             "examples": "Rapid identification versus standard culture for bloodstream infections.",
             "framing_hint": {"role": "economic", "question_type": "economic", "design": "economic_evaluation",
                              "measure": "icer"}},
            {"name": "Laboratory cost per test",
             "description": "Counting the reagents, consumables, staff time and equipment use behind each "
                            "test.",
             "why_it_matters": "Few laboratories know their true cost per test; it also helps you budget "
                               "your own thesis.",
             "examples": "Cost per sample of culture, PCR and sequencing in a teaching laboratory.",
             "framing_hint": {"role": "economic", "question_type": "economic", "design": "economic_evaluation",
                              "measure": "cost", "unit": "sample_isolate"}},
            {"name": "Cost of resistance in livestock production",
             "description": "Treatment failures, longer illness and lost production when infections in "
                            "animals resist treatment.",
             "why_it_matters": "Gives farmers and veterinarians a money reason to use antibiotics "
                               "carefully.",
             "examples": "Cost of treatment failure in mastitis caused by resistant bacteria.",
             "framing_hint": {"role": "economic", "question_type": "economic", "design": "economic_evaluation",
                              "measure": "cost"}},
            {"name": "Losses from spoilage and mycotoxins",
             "description": "Food and feed lost or downgraded because of microbial spoilage or toxin "
                            "contamination.",
             "why_it_matters": "Links microbiology to food security and trade.",
             "examples": "Losses from aflatoxin-contaminated feed; shelf life and losses of dairy products.",
             "framing_hint": {"role": "economic", "question_type": "economic", "design": "economic_evaluation",
                              "measure": "cost"}},
            {"name": "Cost-effectiveness of infection control measures",
             "description": "Comparing the cost of screening, isolation or cleaning with the infections "
                            "they prevent.",
             "why_it_matters": "Hospitals need to know which measures are worth their cost.",
             "examples": "Screening for resistant carriers on admission compared with no screening.",
             "framing_hint": {"role": "economic", "question_type": "economic", "design": "economic_evaluation",
                              "measure": "icer"}},
            {"name": "Value of microbial alternatives",
             "description": "Costs and benefits of probiotics, biofertilisers and biocontrol agents "
                            "compared with antibiotics, chemical fertilisers or pesticides.",
             "why_it_matters": "A product that works must also be affordable for farmers to adopt.",
             "examples": "Partial budget of a biofertiliser trial; cost of probiotic feed additives "
                         "versus antibiotic growth promoters.",
             "framing_hint": {"role": "economic", "question_type": "economic", "design": "economic_evaluation",
                              "measure": "cost"}},
            {"name": "Cost of local production of biological products",
             "description": "The cost of producing enzymes, diagnostic reagents or starter cultures locally "
                            "compared with importing them.",
             "why_it_matters": "Local production can make tests and products cheaper and more available.",
             "examples": "Cost of an in-house ELISA compared with a commercial kit.",
             "framing_hint": {"role": "economic", "question_type": "economic", "design": "economic_evaluation",
                              "measure": "cost"}},
            {"name": "Willingness to pay for testing or safer food",
             "description": "What patients, farmers or consumers would pay for tests or for food that has "
                            "been checked.",
             "why_it_matters": "Shows whether a testing service or certified product could pay for itself.",
             "examples": "Willingness of dairy farmers to pay for mastitis culture and susceptibility "
                         "testing.",
             "framing_hint": {"role": "economic", "question_type": "economic", "design": "cross_sectional"}},
        ],
        "priorities": [
            {"name": "WHO bacterial priority pathogens list",
             "description": "WHO's ranking of antibiotic-resistant bacteria most in need of research and "
                            "new treatments.",
             "why_it_matters": "Topics on listed bacteria are easy to justify. Check the current version "
                               "and which groups it ranks highest.",
             "examples": "Carbapenem-resistant Klebsiella or Acinetobacter; resistant Salmonella.",
             "framing_hint": {"role": "context"}},
            {"name": "WHO fungal priority pathogens list",
             "description": "WHO's ranking of fungi that threaten health and need research attention.",
             "why_it_matters": "Fungal infections are under-studied, so listed fungi offer clear gaps.",
             "examples": "Antifungal susceptibility of Candida auris or Aspergillus fumigatus.",
             "framing_hint": {"role": "context"}},
            {"name": "Global action plan on antimicrobial resistance",
             "description": "The WHO-led global plan that asks countries to improve awareness, "
                            "surveillance, infection prevention, prudent use and research on AMR.",
             "why_it_matters": "Almost any AMR thesis can be tied to one of its objectives.",
             "examples": "A surveillance or stewardship topic linked to a named objective.",
             "framing_hint": {"role": "context"}},
            {"name": "National action plans on AMR",
             "description": "The plan your country has written to put the global action plan into "
                            "practice.",
             "why_it_matters": "Serving a stated national objective strengthens a proposal. Check the "
                               "current version and what it asks for.",
             "examples": "A topic on surveillance gaps or antibiotic use in animals named in the plan.",
             "framing_hint": {"role": "context"}},
            {"name": "One Health approach to AMR",
             "description": "Joint work of the Quadripartite organisations (FAO, UNEP, WHO and WOAH) on "
                            "resistance across people, animals, plants and the environment.",
             "why_it_matters": "Topics that link human, animal and environmental isolates fit this approach "
                               "and are valued by funders.",
             "examples": "Comparing resistance genes in E. coli from people, poultry and wastewater.",
             "framing_hint": {"role": "context"}},
            {"name": "WHO AWaRe antibiotic classification",
             "description": "WHO grouping of antibiotics into Access, Watch and Reserve to guide use.",
             "why_it_matters": "Lets you judge whether resistance or use involves antibiotics that should "
                               "be protected.",
             "examples": "Resistance to Watch and Reserve antibiotics in local isolates.",
             "framing_hint": {"role": "context"}},
            {"name": "Medically and veterinary important antimicrobials",
             "description": "The WHO list of medically important antimicrobials and the WOAH list of "
                            "antimicrobials of veterinary importance.",
             "why_it_matters": "Show which drugs matter most in each sector, useful for animal-use and "
                               "food topics.",
             "examples": "Use of highest priority antimicrobials on farms; resistance to them in food "
                         "isolates.",
             "framing_hint": {"role": "context"}},
            {"name": "WHO priority pathogens for epidemics",
             "description": "WHO's list of viruses and other pathogens with epidemic or pandemic potential "
                            "that need research and countermeasures.",
             "why_it_matters": "Supports virology and diagnostics topics. Check which pathogen families are "
                               "listed now.",
             "examples": "Diagnostics or sequence analysis for a listed virus family.",
             "framing_hint": {"role": "context"}},
            {"name": "Elimination of viral hepatitis by 2030",
             "description": "The WHO global health sector strategy aiming to eliminate viral hepatitis as "
                            "a public health threat by 2030.",
             "why_it_matters": "Hepatitis B and C genotyping, diagnostics and resistance topics serve a "
                               "global target.",
             "examples": "Hepatitis C genotypes in a patient group; evaluating a rapid hepatitis B test.",
             "framing_hint": {"role": "context"}},
            {"name": "Codex Alimentarius food safety standards",
             "description": "International food standards, including guidance on microbiological criteria "
                            "and food-borne resistance.",
             "why_it_matters": "Food microbiology topics can be judged against an international reference.",
             "examples": "Retail food samples compared with microbiological criteria.",
             "framing_hint": {"role": "context"}},
            {"name": "Safe water and sanitation goals",
             "description": "The Sustainable Development Goal on clean water and sanitation for all.",
             "why_it_matters": "Water quality and wastewater topics contribute evidence towards it.",
             "examples": "Microbial quality of drinking water sources in a community.",
             "framing_hint": {"role": "context"}},
            {"name": "WHO Laboratory Biosafety Manual",
             "description": "WHO guidance on assessing risk and working safely with infectious agents.",
             "why_it_matters": "Sets the standard for planning safe lab work and for biosafety topics.",
             "examples": "Risk assessment for a planned thesis; biosafety practice in teaching "
                         "laboratories.",
             "framing_hint": {"role": "context"}},
        ],
    },
}
