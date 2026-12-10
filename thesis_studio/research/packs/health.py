"""Field pack: epidemiology and health (the original Prevalens content; the disease map was reworded for
human public health on 2026-12-03, as in migration 0005)."""

PACK = {'key': 'health',
 'label': 'Epidemiology and health',
 'covers': 'Epidemiology, public health, veterinary public health and One Health',
 'intro': 'For students who study disease in populations of animals or people: how common it is, what drives '
          'it, who it affects, and how it is detected and controlled.',
 'map': {'name': 'Disease map',
         'title': 'Severity x body system',
         'intro': 'Disease areas arranged by how severe they are (columns) and which body system they affect '
                  '(rows). Check every cell for burden, research volume, sample sources and test costs, then '
                  'mark it.',
         'rows_label': 'Body system',
         'columns_label': 'Severity',
         'columns': [{'key': 'severe',
                      'code': 'S',
                      'label': 'Severe',
                      'definition': 'High death rate, outbreak potential, notifiable',
                      'cost_note': 'Lab route: high cost, BSL-3, outbreak-only samples. Data route (records, '
                                   'mapping, modelling, surveys): low cost.'},
                     {'key': 'intermediate',
                      'code': 'I',
                      'label': 'Intermediate',
                      'definition': 'Common and endemic, real health and economic damage',
                      'cost_note': 'Likely sweet spot. Samples from abattoirs, vet hospitals, markets.'},
                     {'key': 'low',
                      'code': 'L',
                      'label': 'Low',
                      'definition': 'Mild or self-limiting',
                      'cost_note': 'Cheapest and easiest. Harder to publish well.'}],
         'rows': [{'code': 'RESP', 'name': 'Respiratory'},
                   {'code': 'GI', 'name': 'Gastrointestinal and foodborne'},
                   {'code': 'BBV', 'name': 'Blood-borne and systemic'},
                   {'code': 'VECT', 'name': 'Vector-borne'},
                   {'code': 'NEURO', 'name': 'Neurological'},
                   {'code': 'REPRO', 'name': 'Reproductive'},
                   {'code': 'SKIN', 'name': 'Skin'},
                   {'code': 'AMR', 'name': 'AMR (cross-cutting)'}],
         'cells': {'AMR-I': 'ESBL E. coli in humans, poultry and milk; MRSA; azithromycin non-susceptibility in '
                            'Salmonella Typhi',
                   'AMR-L': 'Antibiotic prescribing and use patterns in clinics, pharmacies and farms',
                   'AMR-S': 'Pan-resistant and carbapenem-resistant Gram-negatives; XDR typhoid; MDR and XDR-TB',
                   'BBV-I': 'Brucellosis; leptospirosis; enteric fever bacteraemia; occupational needlestick '
                            'exposure',
                   'BBV-L': 'Asymptomatic carriage and screen-detected infection with no current disease',
                   'BBV-S': 'Hepatitis C, hepatitis B, HIV; healthcare-associated bloodstream infection and sepsis; '
                            'transfusion-transmitted infection',
                   'GI-I': 'Non-typhoidal Salmonella, Campylobacter, Shigella; hepatitis A and E; foodborne '
                           'outbreaks',
                   'GI-L': 'Giardia, Entamoeba, soil-transmitted helminths; mild self-limiting gastroenteritis',
                   'GI-S': 'Typhoid including XDR Salmonella Typhi; cholera; acute watery diarrhoea with dehydration '
                           'in under-fives',
                   'NEURO-I': 'Neurocysticercosis; listeriosis; toxoplasmosis in pregnancy',
                   'NEURO-L': 'Few human candidates; Coenurus (gid) in sheep',
                   'NEURO-S': 'Rabies; bacterial meningitis; neonatal tetanus; polio and AFP surveillance',
                   'REPRO-I': 'Brucellosis in pregnancy, Q fever; reproductive tract infections',
                   'REPRO-L': 'Few candidates',
                   'REPRO-S': 'Maternal sepsis; congenital syphilis; mother-to-child transmission of HIV or '
                              'hepatitis B',
                   'RESP-I': 'Seasonal influenza, RSV; extrapulmonary and latent TB; zoonotic (bovine) TB',
                   'RESP-L': 'Upper respiratory tract infections; mild livestock respiratory infection',
                   'RESP-S': 'Pulmonary TB including MDR and XDR-TB; severe pneumonia in under-fives; avian '
                             'influenza H5N1',
                   'SKIN-I': 'Cutaneous leishmaniasis; scabies; lumpy skin disease in livestock',
                   'SKIN-L': 'Ringworm, orf; minor pyoderma',
                   'SKIN-S': 'Cutaneous anthrax; necrotising soft tissue infection',
                   'VECT-I': 'Uncomplicated dengue, chikungunya; vivax malaria; Theileria, Babesia and Anaplasma in '
                             'livestock',
                   'VECT-L': 'Silent tick-borne carriage; vector surveillance with no human cases',
                   'VECT-S': 'Crimean-Congo haemorrhagic fever; severe dengue; falciparum malaria'}},

 'lenses': {'causes': {'label': 'Causes and risks',
                       'question': 'What makes animals or people sick, or helps disease spread?',
                       'description': 'Exposures and practices rather than germs: antibiotic use, residues, '
                                      'toxins, hygiene, animal movement, climate. Topics here usually ask '
                                      'whether an exposure is linked to an outcome.'},
            'groups': {'label': 'Groups at risk',
                       'question': 'Who is most exposed or most affected?',
                       'description': 'People and animal populations at the human-animal interface. Topics '
                                      'here describe or protect a group: its exposure, knowledge, infections '
                                      'or access to care.'},
            'health_system': {'label': 'Health system',
                              'question': 'Do the services that prevent and control disease work?',
                              'description': 'Surveillance, vaccination, veterinary services, laboratories, '
                                             'meat inspection and One Health coordination. Topics here '
                                             'evaluate how well a service reaches people and animals.'},
            'data': {'label': 'Data sources',
                     'question': 'What data already exist that could answer a question?',
                     'description': 'Records and datasets you might be allowed to analyse. A data-route '
                                    'thesis is cheaper and safer than fieldwork, but only if you can really '
                                    'get the data: confirm access early.'},
            'methods': {'label': 'Methods',
                        'question': 'What method could add something new here?',
                        'description': 'Analytical approaches, including AI and GIS. A familiar question '
                                       'answered with a better method can be a real contribution and a skill '
                                       'for a PhD.'},
            'cost': {'label': 'Cost and economics',
                     'question': 'What does it cost, and is control worth it?',
                     'description': 'The money side of disease: losses to farmers, cost of illness, '
                                    'cost-effectiveness of control. In many countries few studies put numbers on '
                                    'these, which can make them useful to policy.'},
            'priorities': {'label': 'Priority lists and policy',
                           'question': 'What do the government and international bodies say is urgent?',
                           'description': 'National plans and global strategies. A topic that serves a '
                                          'stated priority is easier to justify, fund and publish. Check '
                                          "each plan's current version and what it actually says."}},
 'lens_items': {'causes': [{'name': 'Antibiotic use and misuse in livestock and poultry',
                            'description': 'How antibiotics are bought, used and dosed on farms, including '
                                           'use for growth or prevention and use without a veterinarian.',
                            'why_it_matters': 'Drives antimicrobial resistance in animals and people; '
                                              'central to One Health and AMR policy.',
                            'examples': 'Antibiotic use practices on broiler farms and ESBL E. coli '
                                        'carriage; drivers of antibiotic use by dairy farmers.',
                            'framing_hint': {'role': 'exposure', 'question_type': 'risk_factors'}},
                           {'name': 'Antimicrobial residues in milk, meat and eggs',
                            'description': 'Drug residues above safe limits in food of animal origin, often '
                                           'from ignoring withdrawal periods.',
                            'why_it_matters': 'A direct consumer-safety issue that links farm practice to '
                                              'public health.',
                            'examples': 'Residues in raw milk from different supply chains; farmer knowledge '
                                        'of withdrawal periods.',
                            'framing_hint': {'role': 'exposure', 'question_type': 'prevalence'}},
                           {'name': 'Aflatoxins in feed and milk',
                            'description': 'Fungal toxins in stored feed that pass into milk as aflatoxin '
                                           'M1.',
                            'why_it_matters': 'Hot, humid storage conditions favour them; they are '
                                              'carcinogenic and affect children who drink milk.',
                            'examples': 'Aflatoxin M1 in milk by season and feed storage; feed storage '
                                        'practices as risk factors.',
                            'framing_hint': {'role': 'exposure', 'question_type': 'risk_factors'}},
                           {'name': 'Raw milk and the informal milk chain',
                            'description': 'Milk sold without pasteurisation through milkmen, collection '
                                           'points and shops.',
                            'why_it_matters': 'Carries brucellosis, tuberculosis and food-borne bacteria; '
                                              'much milk is sold this way.',
                            'examples': 'Microbial quality along the informal milk chain; raw-milk drinking '
                                        'and brucellosis risk.',
                            'framing_hint': {'role': 'exposure'}},
                           {'name': 'Live-animal markets and slaughter hygiene',
                            'description': 'Live-bird markets, animal markets and informal or backyard '
                                           'slaughter.',
                            'why_it_matters': 'Mixing of animals, people and carcasses spreads zoonoses and '
                                              'food-borne pathogens.',
                            'examples': 'Salmonella or avian influenza risk in live-bird markets; hygiene '
                                        'practices at slaughter points.',
                            'framing_hint': {'role': 'exposure'}},
                           {'name': 'Animal movement and festival trade',
                            'description': 'Movement of animals between farms, markets and cities, including '
                                           'large movements around Eid ul Adha.',
                            'why_it_matters': 'Moves pathogens and ticks over long distances in a short '
                                              'time; a known concern for tick-borne disease.',
                            'examples': 'Network analysis of animal movement; seasonal pattern of tick-borne '
                                        'disease around festival trade.',
                            'framing_hint': {'role': 'exposure', 'question_type': 'spatial'}},
                           {'name': 'Ticks and acaricide use',
                            'description': 'Tick infestation of livestock and how farmers use acaricides, '
                                           'including resistance.',
                            'why_it_matters': 'Ticks carry theileriosis, babesiosis, anaplasmosis and CCHF.',
                            'examples': 'Acaricide use practices and tick burden; risk map of tick-borne '
                                        'disease.',
                            'framing_hint': {'role': 'exposure'}},
                           {'name': 'Climate, heat and floods',
                            'description': 'Temperature, humidity, rainfall and flood events as drivers of '
                                           'disease.',
                            'why_it_matters': 'Climate change and recent floods change vector, water-borne '
                                              'and heat-related disease patterns.',
                            'examples': 'Weather and theileriosis cases over time; disease reports before '
                                        'and after a flood.',
                            'framing_hint': {'role': 'exposure', 'question_type': 'prediction'}},
                           {'name': 'Farm biosecurity and hygiene',
                            'description': 'Measures that keep disease out of and within a farm: cleaning, '
                                           'visitors, new animals, milking hygiene.',
                            'why_it_matters': 'Simple, low-cost practices with large effects; a natural '
                                              'target for interventions.',
                            'examples': 'Biosecurity scores and mastitis on dairy farms; biosecurity on '
                                        'commercial versus backyard poultry farms.',
                            'framing_hint': {'role': 'exposure', 'question_type': 'risk_factors'}},
                           {'name': 'Free-roaming dogs and dog bites',
                            'description': 'Stray and owned free-roaming dogs, their vaccination and bites '
                                           'to people.',
                            'why_it_matters': 'Dog bites are the source of almost all human rabies.',
                            'examples': 'Dog-bite incidence and its distribution; dog population and '
                                        'vaccination coverage in a town.',
                            'framing_hint': {'role': 'exposure'}},
                           {'name': 'Untreated wastewater and environmental contamination',
                            'description': 'Sewage, slaughter waste and farm runoff reaching water, soil and '
                                           'crops.',
                            'why_it_matters': 'Spreads resistant bacteria and parasites between the '
                                              'environment, animals and people.',
                            'examples': 'Resistant E. coli in wastewater-irrigated vegetables; contamination '
                                        'near slaughter points.',
                            'framing_hint': {'role': 'exposure'}}],
                'groups': [{'name': 'Abattoir workers and butchers',
                            'description': 'People who slaughter animals and handle carcasses, blood and '
                                           'offal.',
                            'why_it_matters': 'Occupational exposure to brucellosis, Q fever, CCHF and other '
                                              'zoonoses; often unprotected.',
                            'examples': 'Seroprevalence of brucellosis in butchers; use of protective '
                                        'equipment and its determinants.',
                            'framing_hint': {'role': 'population', 'unit': 'person'}},
                           {'name': 'Smallholder livestock families',
                            'description': 'Households keeping a few cattle, buffaloes, sheep or goats, '
                                           'often sharing living space with them.',
                            'why_it_matters': "Most of the country's livestock is kept this way; close "
                                              'contact raises zoonotic risk.',
                            'examples': 'Knowledge and practices about zoonoses; household-level risk '
                                        'factors for animal and human infection.',
                            'framing_hint': {'role': 'population', 'unit': 'household'}},
                           {'name': 'Women who care for livestock',
                            'description': 'Women who do much of the milking, feeding, cleaning and dung '
                                           'handling.',
                            'why_it_matters': 'Highly exposed yet rarely studied or reached by extension '
                                              'services.',
                            'examples': 'Zoonotic exposure and awareness among women livestock keepers; '
                                        'their role in raw-milk handling.',
                            'framing_hint': {'role': 'population', 'unit': 'person'}},
                           {'name': 'Veterinarians, para-vets and animal health workers',
                            'description': 'Professionals and informal providers who treat animals.',
                            'why_it_matters': 'Occupational zoonotic risk, and their prescribing shapes '
                                              'antibiotic use.',
                            'examples': 'Occupational brucellosis risk in veterinary staff; prescribing '
                                        'practices of para-vets.',
                            'framing_hint': {'role': 'population', 'unit': 'person'}},
                           {'name': 'Children in livestock-keeping households',
                            'description': 'Children who play near, feed or drink milk from household '
                                           'animals.',
                            'why_it_matters': 'Vulnerable to zoonotic infections and to toxins and residues '
                                              'in milk.',
                            'examples': 'Contact with animals and zoonotic infections in children; raw-milk '
                                        'consumption by children.',
                            'framing_hint': {'role': 'population', 'unit': 'person'}},
                           {'name': 'Backyard poultry keepers',
                            'description': 'Households keeping small flocks with little biosecurity or '
                                           'vaccination.',
                            'why_it_matters': 'A reservoir for Newcastle disease, avian influenza and '
                                              'Salmonella close to people.',
                            'examples': 'Biosecurity and disease in backyard flocks; vaccination uptake for '
                                        'Newcastle disease.',
                            'framing_hint': {'role': 'population', 'unit': 'herd_farm'}},
                           {'name': 'Peri-urban dairy colonies',
                            'description': 'Dense clusters of dairy animals at the edges of cities.',
                            'why_it_matters': 'High animal density, waste and milk entering city markets.',
                            'examples': 'Mastitis and milk quality in dairy colonies; waste management and '
                                        'environmental contamination.',
                            'framing_hint': {'role': 'population', 'unit': 'herd_farm'}},
                           {'name': 'Nomadic and transhumant herders',
                            'description': 'Herders who move flocks seasonally.',
                            'why_it_matters': 'Hard to reach with vaccination and surveillance; they move '
                                              'disease across districts.',
                            'examples': 'Vaccination coverage in nomadic flocks; disease reporting and '
                                        'access to services.',
                            'framing_hint': {'role': 'population'}},
                           {'name': 'Working equines and their owners',
                            'description': 'Donkeys, horses and mules used for transport and labour.',
                            'why_it_matters': 'Neglected in research; their health affects livelihoods and '
                                              'some zoonoses (for example glanders).',
                            'examples': 'Health and welfare problems of working donkeys; glanders '
                                        'surveillance.',
                            'framing_hint': {'role': 'population', 'unit': 'animal'}},
                           {'name': 'Consumers of street and market food',
                            'description': 'People eating meat, milk and products bought from markets and '
                                           'street vendors.',
                            'why_it_matters': 'Food-borne disease and residue exposure reach the whole urban '
                                              'population this way.',
                            'examples': 'Microbial contamination of street-vended dairy or meat products; '
                                        'consumer practices.',
                            'framing_hint': {'role': 'population'}}],
                'health_system': [{'name': 'Livestock disease reporting and surveillance',
                                   'description': 'How disease reports flow from farms and vets to district '
                                                  'and regional or national livestock departments.',
                                   'why_it_matters': 'If reporting is incomplete, every estimate built on it '
                                                     'is biased; evaluating it is a recognised study type.',
                                   'examples': 'Completeness and timeliness of disease reporting in a '
                                               'district; evaluation of a surveillance system.',
                                   'framing_hint': {'role': 'setting',
                                                    'question_type': 'distribution',
                                                    'design': 'records_analysis',
                                                    'unit': 'record'}},
                                  {'name': 'Vaccination coverage and the cold chain',
                                   'description': 'How many animals are vaccinated (FMD, HS, PPR and others) '
                                                  'and whether vaccines stay cold enough.',
                                   'why_it_matters': 'Low coverage or broken cold chains explain why '
                                                     'vaccinated herds still fall ill.',
                                   'examples': 'Vaccination coverage survey; cold-chain audit and vaccine '
                                               'failure.',
                                   'framing_hint': {'role': 'setting', 'question_type': 'prevalence'}},
                                  {'name': 'Veterinary prescribing and antibiotic sales',
                                   'description': 'Who prescribes and sells antibiotics for animals, and '
                                                  'whether a prescription is needed in practice.',
                                   'why_it_matters': 'The main lever for reducing antibiotic misuse.',
                                   'examples': 'Simulated-client study of antibiotic sales at veterinary '
                                               'stores; prescribing patterns in clinic records.',
                                   'framing_hint': {'role': 'setting'}},
                                  {'name': 'Diagnostic laboratory use',
                                   'description': 'How often diagnoses are confirmed by a laboratory, and '
                                                  'which tests are used.',
                                   'why_it_matters': 'Unconfirmed diagnoses make records unreliable and hide '
                                                     'outbreaks.',
                                   'examples': 'Use of laboratory confirmation in veterinary hospitals; '
                                               'agreement between clinical and laboratory diagnosis.',
                                   'framing_hint': {'role': 'setting'}},
                                  {'name': 'Informal animal health providers',
                                   'description': 'Untrained or semi-trained people who treat animals.',
                                   'why_it_matters': 'Often the first contact for farmers; their practices '
                                                     'shape outcomes and antibiotic use.',
                                   'examples': 'Practices and knowledge of informal providers; where farmers '
                                               'seek care first.',
                                   'framing_hint': {'role': 'setting'}},
                                  {'name': 'Dog-bite care and rabies prophylaxis',
                                   'description': 'Availability and use of wound care, rabies vaccine and '
                                                  'immunoglobulin after a bite.',
                                   'why_it_matters': 'Deaths from rabies are preventable when exposed people '
                                                     'get timely prophylaxis.',
                                   'examples': 'Completion of post-exposure prophylaxis in hospital records; '
                                               'delays and their causes.',
                                   'framing_hint': {'role': 'setting',
                                                    'design': 'records_analysis',
                                                    'unit': 'record'}},
                                  {'name': 'Meat inspection at slaughter',
                                   'description': 'Ante- and post-mortem inspection at abattoirs and what '
                                                  'happens at informal slaughter points.',
                                   'why_it_matters': 'Inspection records are a cheap source of disease data, '
                                                     'and inspection protects consumers.',
                                   'examples': 'Condemnation causes in abattoir records; coverage of '
                                               'inspection.',
                                   'framing_hint': {'role': 'setting'}},
                                  {'name': 'One Health coordination',
                                   'description': 'How human health, animal health and environment '
                                                  'departments share information and respond together.',
                                   'why_it_matters': 'Zoonoses need joint action; gaps between sectors delay '
                                                     'responses.',
                                   'examples': 'Joint outbreak investigations; information sharing between '
                                               'health and livestock departments.',
                                   'framing_hint': {'role': 'setting',
                                                    'design': 'qualitative',
                                                    'unit': 'person'}},
                                  {'name': "Farmers' access to veterinary services",
                                   'description': 'Distance, cost and trust that decide whether farmers use '
                                                  'veterinary services.',
                                   'why_it_matters': 'Explains under-reporting, late treatment and '
                                                     'self-medication.',
                                   'examples': 'Use of veterinary services and its determinants; mapping '
                                               'service coverage with GIS.',
                                   'framing_hint': {'role': 'setting'}}],
                'data': [{'name': 'District livestock department records',
                          'description': 'Disease reports, outbreak registers and vaccination records kept '
                                         'by livestock departments.',
                          'why_it_matters': 'Years of data may already exist; analysing them needs no '
                                            'fieldwork. Access needs permission.',
                          'examples': 'Trends and spatial clusters of reported diseases over several years.',
                          'framing_hint': {'role': 'data', 'design': 'records_analysis', 'unit': 'record'}},
                         {'name': 'University diagnostic laboratory records',
                          'description': 'Results of samples tested at a university or regional diagnostic '
                                         'laboratory.',
                          'why_it_matters': 'Large numbers of confirmed results; check what is recorded '
                                            '(location, species, test) and for how long.',
                          'examples': 'Seasonal and spatial patterns of laboratory-confirmed diagnoses; '
                                      'trends in antimicrobial resistance results.',
                          'framing_hint': {'role': 'data', 'design': 'records_analysis', 'unit': 'record'}},
                         {'name': 'Veterinary hospital and clinic case records',
                          'description': 'Case registers of veterinary hospitals and clinics.',
                          'why_it_matters': 'Show what farmers bring in and how cases are treated, including '
                                            'antibiotics.',
                          'examples': 'Case mix and treatment patterns; antibiotic prescribing from case '
                                      'records.',
                          'framing_hint': {'role': 'data', 'design': 'records_analysis', 'unit': 'record'}},
                         {'name': 'Abattoir inspection records',
                          'description': 'Records of carcass and organ condemnations at abattoirs.',
                          'why_it_matters': 'A low-cost window on diseases such as hydatidosis, fasciolosis '
                                            'and tuberculosis lesions.',
                          'examples': 'Condemnation rates and causes over time; spatial origin of affected '
                                      'animals.',
                          'framing_hint': {'role': 'data', 'design': 'records_analysis', 'unit': 'record'}},
                         {'name': 'Human hospital records of zoonoses',
                          'description': 'Records of dog bites, CCHF, brucellosis and other zoonoses in '
                                         'human hospitals.',
                          'why_it_matters': 'The human side of One Health questions; needs ethics approval '
                                            'and hospital permission.',
                          'examples': 'Dog-bite cases and prophylaxis; seasonality of CCHF admissions.',
                          'framing_hint': {'role': 'data', 'design': 'records_analysis', 'unit': 'record'}},
                         {'name': 'Livestock census and population data',
                          'description': 'Official counts of animals by district from census and statistics '
                                         'bodies.',
                          'why_it_matters': 'The denominator for rates and risk maps; check which year is '
                                            'the latest available.',
                          'examples': 'Disease rates per animal population by district; mapping livestock '
                                      'density.',
                          'framing_hint': {'role': 'data'}},
                         {'name': 'Weather and climate data',
                          'description': 'Temperature, rainfall and humidity from meteorological services '
                                         'and global reanalysis datasets.',
                          'why_it_matters': 'Free and complete; links disease to climate.',
                          'examples': 'Weather and vector-borne disease cases; climate-based risk maps.',
                          'framing_hint': {'role': 'data', 'question_type': 'prediction'}},
                         {'name': 'Satellite and land-cover data',
                          'description': 'Remote-sensing layers such as vegetation index, land cover and '
                                         'water bodies.',
                          'why_it_matters': 'Free data for environmental risk factors in GIS models.',
                          'examples': 'Ecological niche model of a vector or disease.',
                          'framing_hint': {'role': 'data',
                                           'question_type': 'prediction',
                                           'design': 'spatial_analysis'}},
                         {'name': 'Published studies (for review and meta-analysis)',
                          'description': 'All published studies on a question, for a systematic review.',
                          'why_it_matters': 'Feasible with no budget, and a review from your country can be the '
                                            'first of its kind.',
                          'examples': 'Pooled prevalence of a zoonosis in your country; systematic review of '
                                      'antimicrobial resistance in animals.',
                          'framing_hint': {'role': 'data',
                                           'question_type': 'review',
                                           'design': 'systematic_review',
                                           'measure': 'pooled_estimate'}},
                         {'name': 'International disease reports',
                          'description': 'Official animal disease reports submitted to international bodies.',
                          'why_it_matters': 'Show what has been officially reported, and where reporting may '
                                            'be missing.',
                          'examples': 'Comparison of officially reported outbreaks with published evidence.',
                          'framing_hint': {'role': 'data', 'design': 'records_analysis', 'unit': 'record'}}],
                'methods': [{'name': 'GIS mapping and hotspot detection',
                             'description': 'Mapping cases and finding areas with more cases than expected.',
                             'why_it_matters': 'Turns records into maps that services can act on; builds GIS '
                                               'skills.',
                             'examples': 'Hotspots of a disease across districts.',
                             'framing_hint': {'role': 'method',
                                              'question_type': 'spatial',
                                              'design': 'spatial_analysis',
                                              'measure': 'spatial_cluster'}},
                            {'name': 'Space-time cluster detection',
                             'description': 'Scan statistics that find clusters in both place and time.',
                             'why_it_matters': 'Detects outbreaks in surveillance data even without a '
                                               'denominator (space-time permutation).',
                             'examples': 'Space-time clusters of reported outbreaks.',
                             'framing_hint': {'role': 'method',
                                              'question_type': 'spatial',
                                              'design': 'spatial_analysis',
                                              'measure': 'spatial_cluster'}},
                            {'name': 'Risk mapping with machine learning',
                             'description': 'Models that predict where disease or vectors are likely, from '
                                            'environmental and population layers.',
                             'why_it_matters': 'Combines AI and GIS; useful for targeting surveillance.',
                             'examples': 'Predicted risk map of a vector-borne disease.',
                             'framing_hint': {'role': 'method',
                                              'question_type': 'prediction',
                                              'design': 'modelling',
                                              'measure': 'risk_surface'}},
                            {'name': 'Time-series analysis and forecasting',
                             'description': 'Models of trends and seasonality that forecast cases.',
                             'why_it_matters': 'Early warning from routine records.',
                             'examples': 'Forecasting monthly cases from records and weather.',
                             'framing_hint': {'role': 'method',
                                              'question_type': 'prediction',
                                              'design': 'records_analysis',
                                              'measure': 'discrimination_calibration'}},
                            {'name': 'Diagnostic test evaluation',
                             'description': 'Measuring sensitivity and specificity of a field or rapid test, '
                                            'including Bayesian methods when no perfect reference test '
                                            'exists.',
                             'why_it_matters': 'Tells services which cheap test can be trusted.',
                             'examples': 'Accuracy of a rapid test against a laboratory test.',
                             'framing_hint': {'role': 'method',
                                              'question_type': 'diagnostic',
                                              'design': 'diagnostic_accuracy',
                                              'measure': 'sensitivity_specificity'}},
                            {'name': 'Systematic review and meta-analysis',
                             'description': 'Finding and combining all studies on a question by a protocol.',
                             'why_it_matters': 'Low cost, publishable, and a good first project for learning '
                                               'the literature.',
                             'examples': 'Pooled prevalence or risk factors of a disease in your country.',
                             'framing_hint': {'role': 'method',
                                              'question_type': 'review',
                                              'design': 'systematic_review',
                                              'measure': 'pooled_estimate'}},
                            {'name': 'Transmission modelling',
                             'description': 'Mathematical or simulation models of how infection spreads and '
                                            'how control would work.',
                             'why_it_matters': 'Tests control options that cannot be tried in the field.',
                             'examples': 'Model of vaccination strategies for a livestock disease.',
                             'framing_hint': {'role': 'method', 'design': 'modelling'}},
                            {'name': 'Animal movement network analysis',
                             'description': 'Treating farms and markets as a network linked by animal '
                                            'movements.',
                             'why_it_matters': 'Shows which markets or farms would spread disease most and '
                                               'where to target control.',
                             'examples': 'Network of animal trade around a city market.',
                             'framing_hint': {'role': 'method', 'question_type': 'distribution'}},
                            {'name': 'Validated questionnaires (KAP)',
                             'description': 'Surveys of knowledge, attitudes and practices with pre-tested, '
                                            'reliable questions.',
                             'why_it_matters': 'Cheap and common; worth doing only with a validated tool and '
                                               'a random sample.',
                             'examples': 'Zoonosis knowledge and practices among a high-risk group.',
                             'framing_hint': {'role': 'method',
                                              'question_type': 'kap',
                                              'design': 'cross_sectional',
                                              'measure': 'knowledge_score'}},
                            {'name': 'Molecular epidemiology',
                             'description': 'Typing, sequencing and phylogenetics to trace strains and '
                                            'resistance genes.',
                             'why_it_matters': 'Links cases and sources; needs laboratory access and budget.',
                             'examples': 'Resistance genes in E. coli from animals and people.',
                             'framing_hint': {'role': 'method',
                                              'question_type': 'characterisation',
                                              'design': 'lab_characterisation'}},
                            {'name': 'Participatory epidemiology',
                             'description': 'Structured group methods with farmers (mapping, ranking, '
                                            'seasonal calendars).',
                             'why_it_matters': 'Brings in local knowledge where records are poor.',
                             'examples': 'Farmer-ranked disease priorities in a district.',
                             'framing_hint': {'role': 'method', 'design': 'qualitative'}},
                            {'name': 'Risk assessment',
                             'description': 'Structured estimate of the chance and impact of a hazard along '
                                            'a pathway (for example food safety).',
                             'why_it_matters': 'Recognised approach for food safety and trade; can use '
                                               'published data.',
                             'examples': 'Risk of a food-borne pathogen reaching consumers through the milk '
                                         'chain.',
                             'framing_hint': {'role': 'method', 'design': 'modelling'}}],
                'cost': [{'name': 'Cost of disease to farmers',
                          'description': 'Production losses, treatment and labour costs of a disease on a '
                                         'farm.',
                          'why_it_matters': 'Gives control programmes a reason in money; local figures are '
                                            'often missing.',
                          'examples': 'Cost of mastitis or FMD outbreaks on dairy farms.',
                          'framing_hint': {'role': 'economic',
                                           'question_type': 'economic',
                                           'design': 'economic_evaluation',
                                           'measure': 'cost'}},
                         {'name': 'Cost-effectiveness of vaccination',
                          'description': 'Comparing the cost of vaccinating with the losses it prevents.',
                          'why_it_matters': 'Directly useful for policy decisions.',
                          'examples': 'Is vaccinating against a disease cheaper than treating it?',
                          'framing_hint': {'role': 'economic',
                                           'question_type': 'economic',
                                           'design': 'economic_evaluation',
                                           'measure': 'icer'}},
                         {'name': 'Cost of illness in people',
                          'description': 'Medical costs and lost work from zoonoses such as dog bites or '
                                         'brucellosis.',
                          'why_it_matters': 'Shows the human cost of animal disease.',
                          'examples': 'Cost of post-exposure prophylaxis to families after dog bites.',
                          'framing_hint': {'role': 'economic',
                                           'question_type': 'economic',
                                           'design': 'economic_evaluation',
                                           'measure': 'cost'}},
                         {'name': 'Willingness to pay',
                          'description': 'What farmers would pay for vaccines, tests or veterinary services.',
                          'why_it_matters': 'Tells whether a service could be paid for by its users.',
                          'examples': 'Willingness to pay for brucellosis testing or vaccination.',
                          'framing_hint': {'role': 'economic',
                                           'question_type': 'economic',
                                           'design': 'cross_sectional'}},
                         {'name': 'Partial budget of an on-farm change',
                          'description': 'Simple farm economics of one change, such as better milking '
                                         'hygiene.',
                          'why_it_matters': 'Easy to understand for farmers and extension workers.',
                          'examples': 'Partial budget of a mastitis-control practice.',
                          'framing_hint': {'role': 'economic',
                                           'question_type': 'economic',
                                           'design': 'economic_evaluation',
                                           'measure': 'cost'}},
                         {'name': 'Value chain analysis',
                          'description': 'Following milk, meat or poultry from farm to consumer and where '
                                         'risks and money are.',
                          'why_it_matters': 'Shows where control would have most effect.',
                          'examples': 'Risk points in the informal milk value chain.',
                          'framing_hint': {'role': 'economic', 'design': 'qualitative'}},
                         {'name': 'Burden in DALYs or zDALYs',
                          'description': 'Burden of disease in disability-adjusted life years, with the '
                                         'zDALY adding animal losses for zoonoses.',
                          'why_it_matters': 'One number that compares diseases for prioritisation.',
                          'examples': 'Burden of a zoonosis in one region of your country.',
                          'framing_hint': {'role': 'economic', 'design': 'modelling'}}],
                'priorities': [{'name': 'National action plan on antimicrobial resistance',
                                'description': "Your country's national plan on AMR, usually under the One Health "
                                               'approach.',
                                'why_it_matters': 'Topics on antibiotic use, residues and resistance serve '
                                                  'it directly. Check the current version and its '
                                                  'animal-health objectives.',
                                'examples': 'Any topic on antibiotic use or resistance in animals.',
                                'framing_hint': {'role': 'context'}},
                               {'name': 'One Health zoonotic disease prioritisation',
                                'description': 'A joint human-animal health exercise that ranked the '
                                               'zoonoses a country should focus on (done in many countries).',
                                'why_it_matters': 'Gives an official reason for choosing a zoonosis. Check '
                                                  'which diseases it listed and when.',
                                'examples': 'A topic on a listed priority zoonosis.',
                                'framing_hint': {'role': 'context'}},
                               {'name': 'Zero human rabies deaths from dogs by 2030',
                                'description': 'The global strategic plan to end dog-mediated human rabies '
                                               'by 2030.',
                                'why_it_matters': 'Rabies topics (dog vaccination, bite care, surveillance) '
                                                  'serve a global target.',
                                'examples': 'Dog-bite surveillance or prophylaxis completion.',
                                'framing_hint': {'role': 'context'}},
                               {'name': 'Progressive control of foot-and-mouth disease',
                                'description': 'The international stepwise pathway for FMD control that '
                                               'countries follow.',
                                'why_it_matters': 'Topics on FMD vaccination, outbreaks and losses support '
                                                  "it. Check your country's current stage.",
                                'examples': 'FMD outbreak patterns or vaccination coverage.',
                                'framing_hint': {'role': 'context'}},
                               {'name': 'Global eradication of peste des petits ruminants',
                                'description': 'The international programme to eradicate PPR in sheep and '
                                               'goats by 2030.',
                                'why_it_matters': 'PPR vaccination and surveillance topics serve it.',
                                'examples': 'PPR vaccination coverage in small ruminants.',
                                'framing_hint': {'role': 'context'}},
                               {'name': 'WHO priority bacterial pathogens',
                                'description': "WHO's list of resistant bacteria most in need of research "
                                               'and new antibiotics.',
                                'why_it_matters': 'Resistant E. coli, Klebsiella and Salmonella in animals '
                                                  'and food link to it.',
                                'examples': 'ESBL or carbapenem resistance in food animals.',
                                'framing_hint': {'role': 'context'}},
                               {'name': 'WHO AWaRe antibiotic categories and critically important '
                                        'antimicrobials',
                                'description': 'WHO classifications of antibiotics by how important they are '
                                               'to human medicine.',
                                'why_it_matters': 'Lets you judge whether animal use involves antibiotics '
                                                  'that matter most for people.',
                                'examples': 'Use of critically important antibiotics on farms.',
                                'framing_hint': {'role': 'context'}},
                               {'name': 'Neglected zoonotic diseases roadmap',
                                'description': "WHO's roadmap for neglected tropical diseases, which "
                                               'includes echinococcosis, cysticercosis and rabies.',
                                'why_it_matters': 'Neglected zoonoses have little research and clear policy '
                                                  'interest.',
                                'examples': 'Hydatidosis in slaughtered animals and its human burden.',
                                'framing_hint': {'role': 'context'}},
                               {'name': 'Notifiable animal diseases',
                                'description': 'Diseases that must be reported nationally and '
                                               'internationally.',
                                'why_it_matters': 'Reporting obligations make surveillance evaluation and '
                                                  'outbreak topics relevant.',
                                'examples': 'Reporting completeness for a notifiable disease.',
                                'framing_hint': {'role': 'context'}},
                               {'name': 'Food safety regulation',
                                'description': 'National or regional food authority rules on milk, meat and food '
                                               'handling.',
                                'why_it_matters': 'Topics measuring compliance or contamination inform '
                                                  'regulators. Check the current rules.',
                                'examples': 'Compliance of milk shops with food safety rules.',
                                'framing_hint': {'role': 'context'}}]}}

# Human public health items (2026-12-04): appended to each lens, see health_human.py.
from .health_human import HUMAN as _HUMAN  # noqa: E402

for _lens, _items in _HUMAN.items():
    PACK["lens_items"][_lens].extend(_items)
