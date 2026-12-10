"""Field pack: biotechnology and biochemistry."""

PACK = {
    "key": "biotech",
    "label": "Biotechnology and biochemistry",
    "covers": "Biotechnology, biochemistry, bioinformatics, and industrial, food and agricultural biotechnology",
    "intro": "For students who use enzymes, microbes, plants, genes or computers to make, measure or improve "
             "something useful. Topics here usually develop or optimise a process, characterise a molecule or "
             "organism, or test whether a product works.",
    "map": {
        "title": "Technology x application",
        "intro": "Biotechnology areas arranged by the technology you would use (rows) and where the result "
                 "would be applied (columns). For each cell, check how much has already been published, whether "
                 "you can get the organisms, samples or data, and whether your lab has the equipment, then mark it.",
        "rows_label": "Technology",
        "columns_label": "Application area",
        "columns": [
            {"key": "health", "code": "H", "label": "Health and medicine",
             "definition": "Drugs, vaccines, antimicrobials, diagnostics and therapeutic proteins",
             "cost_note": "Cell-free assays and docking are cheap; cell culture costs more; animal studies are "
                          "costly and need ethics approval; clinical work needs hospital partners."},
            {"key": "food", "code": "F", "label": "Food and nutrition",
             "definition": "Food processing, preservation, safety, fermented foods and nutritional value",
             "cost_note": "Microbial and food quality assays are usually affordable; advanced chromatography or "
                          "mass spectrometry may need a partner lab."},
            {"key": "agriculture", "code": "A", "label": "Agriculture",
             "definition": "Crops, plant protection, soil fertility and animal feed",
             "cost_note": "Tissue culture and microbial assays are moderate; pot trials take a season; field "
                          "trials and transgenic work need land, time and biosafety approval."},
            {"key": "industry", "code": "I", "label": "Industry and energy",
             "definition": "Industrial enzymes, bulk chemicals, biofuels and bioprocess engineering",
             "cost_note": "Enzyme assays and shake-flask fermentation are cheap; bioreactor scale-up and product "
                          "purification cost more; industry partners can supply raw materials."},
            {"key": "environment", "code": "E", "label": "Environment",
             "definition": "Pollution clean-up, waste treatment, biodegradation and environmental monitoring",
             "cost_note": "Isolating and screening degrading microbes is cheap; measuring pollutants by "
                          "chromatography or atomic absorption may need a partner lab; field application is costly."},
        ],
        "rows": [
            {"code": "ENZ", "name": "Enzymes and proteins"},
            {"code": "FER", "name": "Microbial fermentation and bioprocessing"},
            {"code": "GEN", "name": "Genetic engineering and genome editing"},
            {"code": "PLT", "name": "Plant biotechnology and tissue culture"},
            {"code": "NAT", "name": "Bioactive compounds and natural products"},
            {"code": "DX", "name": "Diagnostics and biosensors"},
            {"code": "BIO", "name": "Bioinformatics and computational biology"},
            {"code": "REM", "name": "Environmental biotechnology and bioremediation"},
        ],
        "cells": {
            "ENZ-H": "L-asparaginase from local bacterial isolates as a candidate anti-leukaemia enzyme; "
                     "characterising its activity and stability",
            "ENZ-F": "Pectinase for fruit juice clarification; lactase for lactose-free milk; protease for meat "
                     "tenderising",
            "ENZ-A": "Phytase and xylanase as poultry feed additives that release nutrients from plant feed",
            "ENZ-I": "Thermostable amylase from hot-spring bacteria for starch processing; alkaline protease for "
                     "detergents",
            "ENZ-E": "Laccase and peroxidase for decolourising textile dyes; plastic-degrading enzymes such as "
                     "PET hydrolases",
            "FER-H": "Antibiotic-producing Streptomyces from local soils; selecting probiotic lactic acid "
                     "bacteria",
            "FER-F": "Starter cultures from traditional fermented foods such as yoghurt and pickles; single-cell "
                     "protein from yeast",
            "FER-A": "Biofertilisers from nitrogen-fixing and phosphate-solubilising bacteria; solid-state "
                     "fermentation of crop residues for animal feed",
            "FER-I": "Bioethanol from molasses or crop residues; citric acid production by Aspergillus niger on "
                     "agro-industrial waste",
            "FER-E": "Biogas from animal manure and food waste; bioplastic (polyhydroxyalkanoates) from "
                     "waste-fed bacteria",
            "GEN-H": "Recombinant expression of a vaccine antigen or therapeutic protein in E. coli; CRISPR "
                     "knockout in a cell line to study gene function",
            "GEN-F": "PCR detection of genetically modified ingredients in processed foods; engineered yeast with "
                     "improved fermentation traits",
            "GEN-A": "Transgenic or genome-edited crops for pest, drought or salt tolerance; checking Bt gene "
                     "expression in cotton varieties",
            "GEN-I": "Metabolic engineering of E. coli or yeast to raise the yield of an enzyme or chemical; "
                     "strain improvement by mutagenesis",
            "GEN-E": "Engineered bacteria that sense or take up heavy metals, studied under contained lab "
                     "conditions",
            "PLT-H": "Micropropagation of medicinal plants; callus and cell cultures that produce plant secondary "
                     "metabolites",
            "PLT-F": "Biofortified wheat or rice for iron and zinc; nutritional and antioxidant profiling of "
                     "improved varieties",
            "PLT-A": "Virus-free potato or sugarcane plantlets by meristem culture; somaclonal variation and "
                     "marker-assisted selection for stress tolerance",
            "PLT-I": "Plant cell suspension cultures for pigments or flavours; hairy root cultures induced by "
                     "Agrobacterium rhizogenes",
            "PLT-E": "Phytoremediation of heavy-metal soils with tolerant plants; in vitro conservation of "
                     "threatened plant species",
            "NAT-H": "Antibacterial, antidiabetic or anticancer activity of medicinal plant extracts; "
                     "antimicrobial peptides from local microbes",
            "NAT-F": "Natural antioxidants and preservatives from fruit peels or spices; bioactive peptides from "
                     "milk proteins",
            "NAT-A": "Botanical biopesticides such as neem extracts; antifungal metabolites from Trichoderma or "
                     "Bacillus against plant pathogens",
            "NAT-I": "Microbial pigments and biosurfactants; essential oils for cosmetics and fragrances",
            "NAT-E": "Biosurfactants for oil clean-up; natural coagulants such as Moringa seed for water "
                     "treatment",
            "DX-H": "LAMP assay for a local pathogen; electrochemical sensor for glucose or a disease biomarker",
            "DX-F": "Rapid tests for milk adulterants or food-borne pathogens; enzyme-based sensor for pesticide "
                    "residues on vegetables",
            "DX-A": "PCR or LAMP detection of plant viruses in seed stock; detecting toxin-producing fungi in "
                    "stored grain",
            "DX-I": "Biosensors that monitor glucose or ethanol during fermentation; quality control assays for "
                    "enzyme products",
            "DX-E": "Whole-cell biosensor for heavy metals in water; rapid test for faecal contamination of "
                    "drinking water",
            "BIO-H": "Molecular docking of plant compounds against a drug target; reverse vaccinology to choose "
                     "vaccine epitopes",
            "BIO-F": "Metagenomics of fermented food microbiomes; in silico prediction of bioactive peptides in "
                     "food proteins",
            "BIO-A": "Genome-wide identification of stress-response gene families in a crop; reanalysis of public "
                     "crop transcriptome data",
            "BIO-I": "Computational design to improve enzyme thermostability; homology modelling and molecular "
                     "dynamics of an industrial enzyme",
            "BIO-E": "Metagenomics of polluted soil to find degradation genes; mining public genomes for "
                     "plastic-degrading enzymes",
            "REM-H": "Removing antibiotic residues and resistance genes from hospital wastewater; fungal "
                     "degradation of pharmaceutical pollutants",
            "REM-F": "Microbial or enzymatic degradation of aflatoxins; biological treatment of dairy and "
                     "food-processing effluent",
            "REM-A": "Pesticide-degrading bacteria from farm soil; composting crop residues with microbial "
                     "inoculants",
            "REM-I": "Biological treatment of textile or tannery effluent; turning industrial waste into useful "
                     "products",
            "REM-E": "Hydrocarbon- or plastic-degrading bacteria from contaminated sites; microbial removal of "
                     "chromium or arsenic",
        },
    },
    "lenses": {
        "causes": {
            "label": "Problems and drivers",
            "question": "What problem could a biotechnology or biochemistry solution address?",
            "description": "The practical problems behind a topic: waste streams, low crop yield, drug "
                           "resistance, costly imported enzymes, food spoilage, pollution. Topics here usually "
                           "develop a process or test whether a product solves the problem.",
        },
        "groups": {
            "label": "Organisms, sources and users",
            "question": "Which organisms, materials or users would the work focus on?",
            "description": "Where the biology comes from and who would use the result: local microbial "
                           "isolates, medicinal plants, crops, cell lines, industrial partners and farmers. "
                           "Topics here characterise a source or screen it for something useful.",
        },
        "health_system": {
            "label": "Industry, labs and regulation",
            "question": "Which institutions, rules and facilities shape whether the work can be done and used?",
            "description": "Biosafety, GMO regulation, quality standards, laboratory facilities, patents and "
                           "technology transfer. Topics here study how products move from lab to use, or "
                           "whether they meet standards.",
        },
        "data": {
            "label": "Databases and resources",
            "question": "What data, sequences or collections already exist that could answer a question?",
            "description": "Public databases (UniProt, PDB, NCBI, KEGG), omics datasets, patents and culture "
                           "collections. A computational thesis is cheap and needs no wet lab, but it still "
                           "needs a clear question and some validation.",
        },
        "methods": {
            "label": "Methods and techniques",
            "question": "What technique could add something new here?",
            "description": "Laboratory and computational methods, from enzyme kinetics and fermentation "
                           "optimisation to genome editing, docking and machine learning. A known problem tackled "
                           "with a better method can be a real contribution and a skill for a PhD.",
        },
        "cost": {
            "label": "Cost and economics",
            "question": "What would it cost to make, and is it worth it?",
            "description": "The money side of biotechnology: cost of production, techno-economic analysis and "
                           "the value of replacing imports. Economic figures make a lab result more convincing "
                           "to industry and funders.",
        },
        "priorities": {
            "label": "Strategies, rules and funders",
            "question": "What do national strategies, international agreements and funders say is important?",
            "description": "Biotechnology and bioeconomy strategies, the Sustainable Development Goals, biosafety "
                           "agreements, industry needs and funders' calls. A topic that serves a stated priority is "
                           "easier to justify and fund. Check each document's current version and what it "
                           "actually says.",
        },
    },
    "lens_items": {
        "causes": [
            {"name": "Agro-industrial waste streams",
             "description": "Crop residues and by-products such as molasses, bagasse, rice straw, wheat bran and "
                            "fruit peels that are often burned or dumped.",
             "why_it_matters": "Cheap substrates for fermentation and enzyme production, and using them reduces "
                               "pollution.",
             "examples": "Cellulase production on wheat straw; citric acid or bioethanol from molasses.",
             "framing_hint": {"role": "exposure", "question_type": "method_development",
                              "design": "lab_experiment", "measure": "performance"}},
            {"name": "Dependence on imported enzymes and bioproducts",
             "description": "Industrial enzymes, culture media, starter cultures and reagents that are bought "
                            "from abroad.",
             "why_it_matters": "Local production from local strains could lower costs for industry; a strong "
                               "justification for a production thesis.",
             "examples": "Local production of a detergent protease or textile amylase; a local starter culture "
                         "for yoghurt.",
             "framing_hint": {"role": "exposure", "question_type": "method_development",
                              "design": "lab_experiment"}},
            {"name": "Crop stress from drought, salinity and heat",
             "description": "Abiotic stresses that reduce crop growth and yield, especially where water is scarce "
                            "and soils are salty.",
             "why_it_matters": "Climate change makes stress tolerance a lasting research need, from genes to "
                               "plant growth-promoting microbes.",
             "examples": "Salt-tolerant rhizobacteria that improve wheat growth; expression of stress genes "
                         "in tolerant and sensitive varieties.",
             "framing_hint": {"role": "exposure", "question_type": "causal_effect",
                              "design": "lab_experiment"}},
            {"name": "Plant diseases and insect pests",
             "description": "Fungal, bacterial and viral diseases and insect pests that damage crops in the field "
                            "and in storage.",
             "why_it_matters": "Biological control and resistant varieties can reduce reliance on chemical "
                               "pesticides.",
             "examples": "Trichoderma against a soil-borne fungal pathogen; molecular detection of a crop virus.",
             "framing_hint": {"role": "exposure", "question_type": "causal_effect",
                              "design": "lab_experiment"}},
            {"name": "Antimicrobial resistance and the need for new antimicrobials",
             "description": "Bacteria that no longer respond to common antibiotics, which creates demand for new "
                            "compounds and alternatives.",
             "why_it_matters": "Screening local microbes, plants and peptides for activity is a feasible and "
                               "relevant student topic.",
             "examples": "Activity of a plant extract against resistant bacteria; bacteriophages or "
                         "antimicrobial peptides as alternatives.",
             "framing_hint": {"role": "exposure", "question_type": "causal_effect",
                              "design": "lab_experiment", "unit": "sample_isolate"}},
            {"name": "Food spoilage, adulteration and short shelf life",
             "description": "Microbial spoilage, oxidation and deliberate adulteration of milk, oils, spices and "
                            "other foods.",
             "why_it_matters": "Natural preservatives and rapid tests can improve food safety and reduce waste.",
             "examples": "Natural antimicrobials to extend shelf life; a rapid test for a common milk adulterant.",
             "framing_hint": {"role": "exposure", "question_type": "method_development",
                              "design": "lab_experiment"}},
            {"name": "Mycotoxins in stored grain and feed",
             "description": "Toxins such as aflatoxins made by fungi in poorly stored maize, rice, nuts and "
                            "animal feed.",
             "why_it_matters": "A food and feed safety problem where detection and biological detoxification are "
                               "both active research areas.",
             "examples": "Aflatoxin-degrading bacteria or enzymes; a low-cost detection method for stored grain.",
             "framing_hint": {"role": "exposure", "question_type": "method_development",
                              "design": "lab_experiment"}},
            {"name": "Industrial effluents",
             "description": "Wastewater from textile, tannery, sugar, dairy and pharmaceutical industries carrying "
                            "dyes, metals and organic load.",
             "why_it_matters": "Microbial and enzymatic treatment can be cheaper and cleaner than chemical "
                               "treatment.",
             "examples": "Decolourisation of textile dyes by a bacterial consortium; chromium reduction by "
                         "tannery isolates.",
             "framing_hint": {"role": "exposure", "question_type": "method_development",
                              "design": "lab_experiment", "measure": "performance"}},
            {"name": "Plastic and petroleum hydrocarbon pollution",
             "description": "Plastics and oil products that persist in soil, water and landfills.",
             "why_it_matters": "Finding microbes and enzymes that break them down is a fast-moving field with "
                               "room for local isolates.",
             "examples": "Polyethylene-degrading bacteria from landfill soil; hydrocarbon degradation by isolates "
                         "from oil-contaminated sites.",
             "framing_hint": {"role": "exposure", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Heavy metals and pesticide residues in soil and water",
             "description": "Metals such as chromium, lead and arsenic, and pesticide residues that build up in "
                            "farmland and water.",
             "why_it_matters": "Bioremediation and biosensors offer low-cost ways to detect and reduce them.",
             "examples": "Metal-tolerant bacteria for soil clean-up; pesticide degradation by soil isolates.",
             "framing_hint": {"role": "exposure", "question_type": "characterisation",
                              "design": "lab_characterisation"}},
            {"name": "Metabolic disease and oxidative stress targets",
             "description": "Biochemical targets linked to diabetes, obesity and oxidative damage, such as "
                            "carbohydrate-digesting enzymes and free radicals.",
             "why_it_matters": "Simple enzyme-inhibition and antioxidant assays let students test natural "
                               "compounds cheaply before any animal work.",
             "examples": "Alpha-amylase and alpha-glucosidase inhibition by a plant extract; antioxidant "
                         "capacity of a functional food.",
             "framing_hint": {"role": "exposure", "question_type": "causal_effect",
                              "design": "lab_experiment"}},
        ],
        "groups": [
            {"name": "Microbes from extreme environments",
             "description": "Bacteria, archaea and fungi from hot springs, salt deposits, deserts and cold "
                            "mountain areas.",
             "why_it_matters": "Often make enzymes that stay active under heat, salt or extreme pH, which "
                               "industry values.",
             "examples": "Thermostable enzymes from hot-spring isolates; salt-tolerant enzymes from halophiles.",
             "framing_hint": {"role": "population", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Soil and rhizosphere microbes",
             "description": "Microbes living in soil and around plant roots, including plant growth-promoting "
                            "bacteria and fungi.",
             "why_it_matters": "Easy to sample and a rich source of biofertilisers, biocontrol agents and "
                               "enzymes.",
             "examples": "Phosphate-solubilising bacteria from crop roots; nitrogen-fixing isolates as "
                         "biofertiliser.",
             "framing_hint": {"role": "population", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Lactic acid bacteria and yeasts from traditional fermented foods",
             "description": "Microbes from home-made yoghurt, cheese, pickles, sourdough and fermented drinks.",
             "why_it_matters": "Candidates for local starter cultures and probiotics, with food and health uses.",
             "examples": "Probiotic properties of isolates from home-made yoghurt; exopolysaccharide-producing "
                         "strains.",
             "framing_hint": {"role": "population", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Medicinal and aromatic plants",
             "description": "Plants used in traditional medicine or for their oils and flavours.",
             "why_it_matters": "A source of bioactive compounds; many local species have little laboratory "
                               "evidence behind their traditional use.",
             "examples": "Antibacterial and antioxidant activity of a traditional remedy; identifying active "
                         "compounds by chromatography.",
             "framing_hint": {"role": "population", "question_type": "characterisation",
                              "design": "lab_characterisation"}},
            {"name": "Actinomycetes and antibiotic producers",
             "description": "Filamentous bacteria such as Streptomyces, found in soil and sediments, that make "
                            "many natural antibiotics.",
             "why_it_matters": "Under-explored local habitats may hold strains with new activity.",
             "examples": "Screening soil actinomycetes for activity against resistant bacteria.",
             "framing_hint": {"role": "population", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Filamentous fungi",
             "description": "Moulds such as Aspergillus, Trichoderma and Penicillium used in industry and "
                            "agriculture.",
             "why_it_matters": "Workhorses for enzyme and organic acid production and for biological control.",
             "examples": "Cellulase production by Trichoderma; citric acid production by Aspergillus niger.",
             "framing_hint": {"role": "population", "question_type": "method_development",
                              "design": "lab_experiment", "unit": "sample_isolate"}},
            {"name": "Staple and cash crops and their local varieties",
             "description": "Wheat, rice, maize, cotton, sugarcane, potato and fruit crops, including local "
                            "landraces.",
             "why_it_matters": "Local varieties may carry useful genes, and improving these crops has direct "
                               "economic value.",
             "examples": "Molecular markers for stress tolerance in wheat landraces; tissue culture of a local "
                         "fruit variety.",
             "framing_hint": {"role": "population", "question_type": "characterisation"}},
            {"name": "Microalgae and cyanobacteria",
             "description": "Microscopic algae and photosynthetic bacteria from fresh water, ponds and saline "
                            "water.",
             "why_it_matters": "Sources of biofuel, pigments, protein and wastewater treatment, grown with light "
                               "and simple media.",
             "examples": "Lipid content of local microalgae for biodiesel; algae for nutrient removal from "
                         "wastewater.",
             "framing_hint": {"role": "population", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Model organisms and cell lines",
             "description": "E. coli, yeast, plant models and cultured human or animal cell lines used as tools.",
             "why_it_matters": "Standard hosts make cloning, expression and toxicity testing reproducible.",
             "examples": "Expressing a local enzyme gene in E. coli; cytotoxicity of an extract on a cancer cell "
                         "line.",
             "framing_hint": {"role": "population", "design": "lab_experiment"}},
            {"name": "Industrial partners",
             "description": "Food, textile, sugar, pharmaceutical, leather and feed companies that use or could "
                            "use biotechnology.",
             "why_it_matters": "A partner can supply raw materials, a real problem and a route to use; it also "
                               "strengthens a thesis proposal.",
             "examples": "Optimising an enzyme for a local textile mill; treating a factory's effluent.",
             "framing_hint": {"role": "population"}},
            {"name": "Farmers and end users of biotech products",
             "description": "Farmers, food processors and consumers who decide whether to adopt biofertilisers, "
                            "biopesticides, improved seed or new foods.",
             "why_it_matters": "A product only helps if people use it; their knowledge and attitudes can be "
                               "studied directly.",
             "examples": "Farmers' awareness and use of biofertilisers; consumer attitudes to genetically "
                         "modified food.",
             "framing_hint": {"role": "population", "question_type": "kap",
                              "design": "cross_sectional", "unit": "person"}},
        ],
        "health_system": [
            {"name": "Institutional biosafety committees and containment",
             "description": "Committees and rules that approve work with recombinant organisms and pathogens and "
                            "set the containment level.",
             "why_it_matters": "Genetic engineering topics need approval before work starts; plan for it early.",
             "examples": "Biosafety practices in university biotechnology labs; awareness of containment rules "
                         "among students.",
             "framing_hint": {"role": "setting"}},
            {"name": "Regulation of GM and genome-edited organisms",
             "description": "How countries decide whether genetically modified and genome-edited crops, foods "
                            "and microbes can be tested and released.",
             "why_it_matters": "Decides which products can leave the lab; rules for genome editing differ between "
                               "countries and are changing.",
             "examples": "Comparison of national rules on genome-edited crops; the approval path for a GM crop.",
             "framing_hint": {"role": "setting", "design": "qualitative"}},
            {"name": "Food safety and quality standards",
             "description": "National and international standards for food additives, enzymes, probiotics and "
                            "contaminant limits.",
             "why_it_matters": "A food product or test only matters if it meets the standards that apply to it.",
             "examples": "Compliance of market products with contaminant limits; quality of commercial "
                         "probiotic products against label claims.",
             "framing_hint": {"role": "setting", "question_type": "characterisation",
                              "design": "lab_characterisation"}},
            {"name": "Laboratory quality and good laboratory practice",
             "description": "Accreditation, calibration, standard operating procedures and quality control in "
                            "research and testing labs.",
             "why_it_matters": "Results that industry or regulators can trust need validated methods and quality "
                               "control.",
             "examples": "Validating a test method for a testing lab; comparing results between labs.",
             "framing_hint": {"role": "setting"}},
            {"name": "Technology transfer and university-industry links",
             "description": "How lab results become products: licensing, spin-off companies, contract research "
                            "and incubators.",
             "why_it_matters": "Many promising results never leave the lab; studying the barriers is useful for "
                               "policy.",
             "examples": "Barriers to commercialising university biotechnology research; case studies of "
                         "local biotech start-ups.",
             "framing_hint": {"role": "setting", "design": "qualitative", "unit": "person"}},
            {"name": "Patents and intellectual property",
             "description": "Patents that protect enzymes, strains, processes and products, and who holds them.",
             "why_it_matters": "A patent search shows what is already protected and where there is freedom to "
                               "work.",
             "examples": "Patent landscape of a class of industrial enzymes; patenting trends in agricultural "
                         "biotechnology.",
             "framing_hint": {"role": "setting", "question_type": "distribution",
                              "design": "records_analysis", "unit": "record"}},
            {"name": "Registration of herbal, nutraceutical and biological products",
             "description": "The rules for registering herbal medicines, food supplements, biopesticides and "
                            "biofertilisers.",
             "why_it_matters": "Explains what evidence a product would need before it could reach users.",
             "examples": "Quality of herbal products on the market; evidence required to register a biopesticide.",
             "framing_hint": {"role": "setting"}},
            {"name": "Commercial tissue culture labs and seed systems",
             "description": "Public and private labs that produce plantlets and seed, and the certification that "
                            "checks them.",
             "why_it_matters": "Disease-free planting material depends on reliable labs and testing.",
             "examples": "Virus testing of tissue-culture plantlets from commercial labs; contamination problems "
                         "in commercial micropropagation.",
             "framing_hint": {"role": "setting"}},
            {"name": "Shared research facilities and equipment access",
             "description": "Central labs, sequencing services, chromatography and bioreactor facilities that "
                            "students can use.",
             "why_it_matters": "Feasibility often depends on which equipment you can actually reach; check before "
                               "choosing a topic.",
             "examples": "A topic designed around a fermenter or HPLC available in your department.",
             "framing_hint": {"role": "setting"}},
            {"name": "Ethics approval for animal and human material",
             "description": "Approval needed for work with laboratory animals, human cells, blood or patient "
                            "samples.",
             "why_it_matters": "Adds time and cost; cell-free and in vitro designs can avoid it at the early "
                               "stage.",
             "examples": "Planning a toxicity study with the minimum number of animals; using cell lines instead.",
             "framing_hint": {"role": "setting"}},
        ],
        "data": [
            {"name": "UniProt protein sequences and annotations",
             "description": "A curated database of protein sequences with function, domains and literature "
                            "links.",
             "why_it_matters": "The starting point for choosing, comparing and modelling enzymes and other "
                               "proteins.",
             "examples": "Comparing sequences of an enzyme family; choosing a target protein for docking.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "Protein structure databases (PDB and AlphaFold)",
             "description": "Experimentally solved structures in the Protein Data Bank and predicted structures in "
                            "the AlphaFold database.",
             "why_it_matters": "Structures make docking, molecular dynamics and protein engineering possible "
                               "without a wet lab.",
             "examples": "Docking natural compounds into a drug target; studying the active site of an enzyme.",
             "framing_hint": {"role": "data", "question_type": "prediction",
                              "design": "computational_analysis"}},
            {"name": "NCBI sequence and genome resources",
             "description": "GenBank sequences, genome assemblies and the Sequence Read Archive of raw "
                            "sequencing data.",
             "why_it_matters": "Free genomes and reads support gene mining, phylogenetics and comparative "
                               "genomics.",
             "examples": "Mining genomes for a biosynthetic gene cluster; reanalysing raw reads from a public "
                         "study.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "Metabolic pathway databases (KEGG and MetaCyc)",
             "description": "Maps of metabolic pathways, enzymes and reactions across organisms.",
             "why_it_matters": "Help plan metabolic engineering and interpret omics results.",
             "examples": "Reconstructing a degradation pathway in a bacterium; pathway enrichment of gene "
                         "expression data.",
             "framing_hint": {"role": "data", "design": "computational_analysis"}},
            {"name": "Compound and bioactivity databases",
             "description": "Databases such as PubChem and ChEMBL that list chemical structures and measured "
                            "biological activity.",
             "why_it_matters": "Supply ligands for docking and show what is already known about a compound.",
             "examples": "Building a library of plant compounds for virtual screening; checking known activity "
                         "of a compound.",
             "framing_hint": {"role": "data", "question_type": "prediction",
                              "design": "computational_analysis"}},
            {"name": "Enzyme databases (BRENDA and CAZy)",
             "description": "Collections of enzyme properties and kinetic data, and of carbohydrate-active enzyme "
                            "families.",
             "why_it_matters": "Let you compare your enzyme with published ones and place it in a family.",
             "examples": "Comparing the kinetics of a new isolate's enzyme with reported values.",
             "framing_hint": {"role": "data"}},
            {"name": "Public omics datasets",
             "description": "Gene expression, proteomics and metabolomics data in repositories such as GEO, "
                            "ArrayExpress, PRIDE and MetaboLights.",
             "why_it_matters": "Reanalysing existing data can answer new questions at almost no cost.",
             "examples": "Stress-responsive genes from public crop expression data; biomarkers from a public "
                         "dataset.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "Plant genome databases",
             "description": "Genome browsers and resources for crops and model plants, such as Ensembl Plants "
                            "and Phytozome.",
             "why_it_matters": "Support genome-wide gene family studies and marker design without new sequencing.",
             "examples": "Genome-wide analysis of a transcription factor family in a crop.",
             "framing_hint": {"role": "data", "question_type": "characterisation",
                              "design": "computational_analysis"}},
            {"name": "Patent databases",
             "description": "Free patent search systems such as Google Patents, WIPO Patentscope and Espacenet.",
             "why_it_matters": "Show prior art and commercial interest; a patent landscape can be a thesis in "
                               "itself.",
             "examples": "Patent trends for biosurfactants or plastic-degrading enzymes.",
             "framing_hint": {"role": "data", "question_type": "distribution",
                              "design": "records_analysis", "unit": "record"}},
            {"name": "Culture collections and strain repositories",
             "description": "International and national collections that supply reference strains and preserve "
                            "new isolates.",
             "why_it_matters": "Reference strains make results comparable, and depositing your isolates makes "
                               "them reusable.",
             "examples": "Comparing local isolates with a reference strain; depositing a new strain with a "
                         "collection.",
             "framing_hint": {"role": "data", "unit": "sample_isolate"}},
            {"name": "Trade and production statistics",
             "description": "Import, export and production data from national statistics bodies, UN Comtrade "
                            "and FAOSTAT.",
             "why_it_matters": "Show how much of a product is imported, which supports import-substitution and "
                               "economic arguments.",
             "examples": "Trends in enzyme imports as context for a local production study.",
             "framing_hint": {"role": "data", "design": "records_analysis", "unit": "record"}},
            {"name": "Published studies (for review and meta-analysis)",
             "description": "All published studies on a question, gathered for a systematic review.",
             "why_it_matters": "Feasible with no budget, and maps what is known before lab work begins.",
             "examples": "Systematic review of microbial degradation of a pollutant; pooled antimicrobial "
                         "activity of a plant genus.",
             "framing_hint": {"role": "data", "question_type": "review",
                              "design": "systematic_review", "measure": "pooled_estimate"}},
        ],
        "methods": [
            {"name": "Enzyme purification and kinetics",
             "description": "Purifying an enzyme by precipitation and chromatography, then measuring its "
                            "kinetics, optimum conditions and stability.",
             "why_it_matters": "Core biochemistry that is affordable and gives clear, publishable results.",
             "examples": "Purification and characterisation of a protease from a local isolate.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Fermentation optimisation with response surface methodology",
             "description": "Statistical designs that change several conditions at once to find the best yield.",
             "why_it_matters": "More efficient than changing one factor at a time and widely used in "
                               "bioprocessing.",
             "examples": "Optimising medium and conditions for amylase production on agro-waste.",
             "framing_hint": {"role": "method", "question_type": "method_development",
                              "design": "lab_experiment", "measure": "performance", "unit": "sample_isolate"}},
            {"name": "Gene cloning and recombinant protein expression",
             "description": "Inserting a gene into a vector and producing its protein in a host such as E. coli "
                            "or yeast.",
             "why_it_matters": "Makes enough protein to study or use; a valuable skill but needs reagents and "
                               "biosafety approval.",
             "examples": "Cloning and expressing a thermostable enzyme gene from a hot-spring isolate.",
             "framing_hint": {"role": "method", "question_type": "method_development",
                              "design": "lab_experiment"}},
            {"name": "CRISPR genome editing",
             "description": "Targeted changes to genes using CRISPR systems in microbes, plants or cells.",
             "why_it_matters": "Tests gene function directly; costly and technically demanding, so best with an "
                               "experienced lab.",
             "examples": "Knocking out a gene to test its role in stress tolerance or product yield.",
             "framing_hint": {"role": "method", "question_type": "causal_effect",
                              "design": "lab_experiment"}},
            {"name": "Molecular docking and molecular dynamics simulation",
             "description": "Computer methods that predict how a compound binds a protein and how stable the "
                            "complex is over time.",
             "why_it_matters": "Low cost and quick, but predictions need lab confirmation to be convincing.",
             "examples": "Docking plant compounds against a bacterial enzyme, then simulating the best complexes.",
             "framing_hint": {"role": "method", "question_type": "prediction",
                              "design": "computational_analysis"}},
            {"name": "Chromatography, mass spectrometry and metabolomics",
             "description": "HPLC, GC-MS and LC-MS to identify and measure compounds in extracts, cultures and "
                            "foods.",
             "why_it_matters": "Turns 'an extract works' into 'this compound works'; may need a partner lab.",
             "examples": "Profiling compounds in an active plant extract; measuring a fermentation product.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation"}},
            {"name": "Machine learning for protein and enzyme design",
             "description": "Models trained on sequence and structure data to predict function, stability or "
                            "better variants.",
             "why_it_matters": "A fast-growing area that needs a computer more than a wet lab.",
             "examples": "Predicting enzyme thermostability from sequence; classifying antimicrobial peptides.",
             "framing_hint": {"role": "method", "question_type": "prediction",
                              "design": "computational_analysis", "measure": "performance"}},
            {"name": "Plant tissue culture protocol optimisation",
             "description": "Finding the best medium, hormones and conditions for regeneration or "
                            "micropropagation of a plant.",
             "why_it_matters": "Affordable, practical and useful to nurseries and conservation.",
             "examples": "An efficient micropropagation protocol for a medicinal or fruit plant.",
             "framing_hint": {"role": "method", "question_type": "method_development",
                              "design": "lab_experiment", "measure": "performance"}},
            {"name": "Biosensor fabrication and validation",
             "description": "Building a sensor from an enzyme, antibody, DNA or whole cell and testing its "
                            "detection limit, accuracy and stability.",
             "why_it_matters": "Low-cost detection is in demand for food, health and the environment.",
             "examples": "An enzyme-based electrode for pesticide detection; a paper-based test for a "
                         "contaminant.",
             "framing_hint": {"role": "method", "question_type": "method_development",
                              "design": "lab_experiment", "measure": "performance"}},
            {"name": "Antimicrobial and bioactivity screening",
             "description": "Standard assays such as disc diffusion, minimum inhibitory concentration and "
                            "antioxidant tests.",
             "why_it_matters": "Cheap and quick first tests; follow standard guidelines so results can be "
                               "compared.",
             "examples": "Minimum inhibitory concentration of extracts against resistant bacteria.",
             "framing_hint": {"role": "method", "question_type": "causal_effect",
                              "design": "lab_experiment", "unit": "sample_isolate"}},
            {"name": "Microbial isolation, screening and molecular identification",
             "description": "Isolating microbes, screening them for a useful activity and identifying the best "
                            "ones by ribosomal RNA gene sequencing.",
             "why_it_matters": "The usual first step for enzyme, biocontrol and bioremediation topics.",
             "examples": "Screening soil isolates for cellulase activity and identifying the best producer.",
             "framing_hint": {"role": "method", "question_type": "characterisation",
                              "design": "lab_characterisation", "unit": "sample_isolate"}},
            {"name": "Systematic review and meta-analysis",
             "description": "Finding and combining all studies on a question by a written protocol.",
             "why_it_matters": "Low cost, publishable, and a good way to learn the literature before lab work.",
             "examples": "Systematic review of plant extracts tested against a resistant pathogen.",
             "framing_hint": {"role": "method", "question_type": "review",
                              "design": "systematic_review", "measure": "pooled_estimate"}},
        ],
        "cost": [
            {"name": "Cost of production",
             "description": "Adding up substrate, media, energy, labour and purification costs for making an "
                            "enzyme or bioproduct.",
             "why_it_matters": "Shows whether a lab process could be affordable in practice.",
             "examples": "Production cost of a protease made on agro-waste compared with synthetic medium.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Techno-economic analysis of a bioprocess",
             "description": "Modelling the equipment, operating costs and income of a process at a larger scale.",
             "why_it_matters": "Turns a lab result into a case that industry and funders can judge.",
             "examples": "Techno-economic model of bioethanol or biogas production from local residues.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Import substitution value",
             "description": "Comparing the cost of a locally made product with the imported one it could "
                            "replace.",
             "why_it_matters": "A clear argument for local production that policy makers understand.",
             "examples": "Value of replacing an imported enzyme or starter culture with a local one.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Value of low-cost substrates from waste",
             "description": "How much cheaper production becomes when waste replaces purchased raw materials.",
             "why_it_matters": "Links cost savings to waste reduction, a circular bioeconomy argument.",
             "examples": "Cost saving from fruit peel instead of commercial pectin for pectinase production.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Cost comparison of a new test or biosensor",
             "description": "Cost per test of a new diagnostic or sensor compared with the standard method.",
             "why_it_matters": "A cheaper test is only useful if it is also accurate enough; report both.",
             "examples": "Cost per sample of a LAMP assay compared with conventional PCR.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Farm-level economics of biotech inputs",
             "description": "Partial budgets of using biofertilisers, biopesticides or tissue-culture planting "
                            "material on a farm.",
             "why_it_matters": "Farmers adopt products that pay; simple farm economics show whether they do.",
             "examples": "Partial budget of a biofertiliser compared with chemical fertiliser.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
            {"name": "Willingness to pay and market acceptance",
             "description": "What farmers, processors or consumers would pay for a biotech product or service.",
             "why_it_matters": "Shows whether there is a market before money is spent on scale-up.",
             "examples": "Willingness to pay for virus-free seed potatoes or a probiotic product.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "cross_sectional", "unit": "person"}},
            {"name": "Life cycle assessment",
             "description": "Measuring the environmental footprint of a product or process from raw material to "
                            "disposal.",
             "why_it_matters": "Tests the claim that a bio-based product is greener than the one it replaces.",
             "examples": "Life cycle comparison of a bioplastic with a petroleum plastic.",
             "framing_hint": {"role": "economic", "design": "modelling"}},
            {"name": "Scale-up costs and the lab-to-market gap",
             "description": "How costs and yields change when a process moves from flask to fermenter to plant.",
             "why_it_matters": "Explains why many lab successes are never used and where the main costs lie.",
             "examples": "Comparing yield and cost of an enzyme at flask and bench-fermenter scale.",
             "framing_hint": {"role": "economic", "question_type": "economic",
                              "design": "economic_evaluation", "measure": "cost"}},
        ],
        "priorities": [
            {"name": "National biotechnology and bioeconomy strategies",
             "description": "Government plans that set goals for biotechnology, the bioeconomy and research "
                            "investment.",
             "why_it_matters": "A topic that serves a stated national goal is easier to justify. Check the current "
                               "version and its priority areas.",
             "examples": "A local enzyme or biofertiliser topic linked to an industrial or agricultural goal.",
             "framing_hint": {"role": "context"}},
            {"name": "Sustainable Development Goals",
             "description": "The UN global goals, including zero hunger, good health, clean water, affordable "
                            "clean energy and climate action.",
             "why_it_matters": "Most biotechnology topics can be linked to one or more goals; name the specific "
                               "goal and target.",
             "examples": "Biofortification for zero hunger; wastewater bioremediation for clean water.",
             "framing_hint": {"role": "context"}},
            {"name": "National biosafety rules and guidelines",
             "description": "National laws and guidelines on work with, and release of, genetically modified "
                            "organisms.",
             "why_it_matters": "Decide what genetic engineering work is allowed and what approval it needs. Check "
                               "the current rules in your country.",
             "examples": "Any topic involving recombinant DNA, transgenic plants or engineered microbes.",
             "framing_hint": {"role": "context"}},
            {"name": "Cartagena Protocol on Biosafety",
             "description": "The international agreement on the safe transfer, handling and use of living "
                            "modified organisms.",
             "why_it_matters": "Shapes national biosafety systems and the movement of GM organisms between "
                               "countries.",
             "examples": "Risk assessment of a GM crop; biosafety capacity in research institutions.",
             "framing_hint": {"role": "context"}},
            {"name": "Convention on Biological Diversity and the Nagoya Protocol",
             "description": "International agreements on conserving biodiversity and sharing benefits from the "
                            "use of genetic resources.",
             "why_it_matters": "Matter when you collect, share or commercialise local strains and plants; check "
                               "what permits are needed.",
             "examples": "Bioprospecting of local microbes or medicinal plants with proper access permits.",
             "framing_hint": {"role": "context"}},
            {"name": "Industry needs and import substitution",
             "description": "Problems and products that local industries say they need, often found through "
                            "industry associations and partners.",
             "why_it_matters": "A topic that answers a real industry need is easier to fund and more likely to "
                               "be used.",
             "examples": "An enzyme a local textile or food industry currently imports.",
             "framing_hint": {"role": "context"}},
            {"name": "Funders' calls and research council priorities",
             "description": "Themes announced by national research councils, higher education bodies and "
                            "international funders.",
             "why_it_matters": "Aligning with a current call can bring funding for reagents and equipment. Check "
                               "deadlines and eligibility.",
             "examples": "A topic shaped to fit a current national or international grant call.",
             "framing_hint": {"role": "context"}},
            {"name": "WHO bacterial priority pathogens list",
             "description": "The World Health Organization's list of antibiotic-resistant bacteria most in need "
                            "of new treatments.",
             "why_it_matters": "Antimicrobial discovery topics are stronger when tested against listed pathogens.",
             "examples": "Activity of new compounds against a listed resistant pathogen.",
             "framing_hint": {"role": "context"}},
            {"name": "National action plans on antimicrobial resistance",
             "description": "National plans under the One Health approach to slow antimicrobial resistance.",
             "why_it_matters": "Support topics on new antimicrobials, alternatives to antibiotics and rapid "
                               "diagnostics. Check the current version.",
             "examples": "Bacteriophage or antimicrobial peptide alternatives to antibiotics.",
             "framing_hint": {"role": "context"}},
            {"name": "Food security and climate adaptation plans",
             "description": "National and international plans to raise food production and adapt farming to "
                            "climate change.",
             "why_it_matters": "Support topics on stress-tolerant crops, biofertilisers and reducing post-harvest "
                               "loss. Check what the current plans actually say.",
             "examples": "Drought-tolerance genes in a staple crop; microbial inoculants for saline soils.",
             "framing_hint": {"role": "context"}},
            {"name": "Pollution control and circular economy policies",
             "description": "Environmental rules on effluents, plastics and waste, and policies that promote "
                            "recycling and bio-based products.",
             "why_it_matters": "Bioremediation and waste-to-product topics serve them directly. Check the "
                               "standards that apply locally.",
             "examples": "Treating effluent to meet discharge standards; biodegradable plastic from waste.",
             "framing_hint": {"role": "context"}},
        ],
    },
}
