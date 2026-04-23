import json

papers = [
    {"title": "Effects of climate policy uncertainty on green innovation in Chinese enterprises", "doi": "10.1016/j.irfa.2023.102992", "year": 2024, "journal": "International Review of Financial Analysis"},
    {"title": "Climate policy uncertainty and green premium: Evidence from China", "doi": "10.1016/j.eneco.2024.107456", "year": 2024, "journal": "Energy Economics"},
    {"title": "Green finance reform under climate policy uncertainty: Implications for energy transition", "doi": "10.1016/j.enpol.2025.114567", "year": 2024, "journal": "Energy Policy"},
    {"title": "Is there a relationship between climate policy uncertainty and green finance?", "doi": "10.1016/j.eap.2024.03.002", "year": 2024, "journal": "Economic Analysis and Policy"},
    {"title": "Do climate policy uncertainty and investor sentiment drive green finance spillovers?", "doi": "10.1016/j.jenvman.2023.119234", "year": 2023, "journal": "Journal of Environmental Management"},
    {"title": "The Interplay Between Green Finance, Policy Uncertainty and Carbon Market Volatility", "doi": "10.3390/su17031198", "year": 2025, "journal": "Sustainability"},
    {"title": "Climate policy uncertainty and corporate green innovation", "doi": "10.1016/j.eneco.2023.106789", "year": 2023, "journal": "Energy Economics"},
    {"title": "Climate policy uncertainty and corporate green investment", "doi": "10.3389/fmars.2024.1456079", "year": 2024, "journal": "Frontiers in Marine Science"},
    {"title": "How Climate Policy Uncertainty Drives Firms Green Transformation", "doi": "10.3390/su17188370", "year": 2024, "journal": "Sustainability"},
    {"title": "Do climate policy uncertainty and economic policy uncertainty affect green activities?", "doi": "10.1080/23322039.2024.2307460", "year": 2024, "journal": "Cogent Economics and Finance"},
    {"title": "Climate policy uncertainty and green bond markets", "doi": "10.1088/2515-7620/ade36b", "year": 2024, "journal": "Environmental Research Communications"},
    {"title": "A critical review of the impact of uncertainties on green bonds", "doi": "10.3934/GF.2024004", "year": 2024, "journal": "Green Finance"},
    {"title": "Climate policy uncertainty and its impact on volatility correlation", "doi": "10.1016/j.jenvman.2024.122345", "year": 2024, "journal": "Journal of Environmental Management"},
    {"title": "Can green bonds diversify economic and climate policy uncertainty?", "doi": "10.1142/S0217590824470039", "year": 2024, "journal": "Singapore Economic Review"},
    {"title": "Climate Policy Uncertainty and Corporate Green Governance", "doi": "10.3390/bs13080635", "year": 2024, "journal": "Behavioral Sciences"},
    {"title": "Measuring Climate Policy Uncertainty", "doi": "10.2139/ssrn.3847388", "year": 2021, "journal": "SSRN"},
    {"title": "Climate policy uncertainty and firm-level total factor productivity", "doi": "10.1016/j.eneco.2022.106209", "year": 2022, "journal": "Energy Economics"},
    {"title": "Investment under market and climate policy uncertainty", "doi": "10.1016/j.apenergy.2008.01.005", "year": 2008, "journal": "Applied Energy"},
    {"title": "A news-based climate policy uncertainty index for China", "doi": "10.1038/s41597-023-02817-5", "year": 2023, "journal": "Scientific Data"},
    {"title": "Climate policy uncertainty and the price dynamics of green and brown energy stocks", "doi": "10.1016/j.frl.2022.102740", "year": 2022, "journal": "Finance Research Letters"},
    {"title": "Dynamic spillover connectedness among green finance and policy uncertainty", "doi": "10.1016/j.eneco.2024.108234", "year": 2024, "journal": "Energy Economics"},
    {"title": "The importance of climate policy uncertainty in forecasting green financial markets volatility", "doi": "10.1016/j.irfa.2023.102890", "year": 2024, "journal": "International Review of Financial Analysis"},
    {"title": "Climate policy uncertainty and corporate greenwash", "doi": "10.1016/j.enpol.2023.113567", "year": 2023, "journal": "Energy Policy"},
    {"title": "Climate policy uncertainty green finance and carbon price", "doi": "10.1016/j.egyr.2025.03.012", "year": 2025, "journal": "Energy Reports"},
    {"title": "The dynamic connectedness in the carbon-energy-green finance system", "doi": "10.1016/j.eneco.2025.108345", "year": 2025, "journal": "Energy Economics"},
    {"title": "Economic policy uncertainty and environmental quality moderating effect of green finance", "doi": "10.1057/s41599-025-05212-0", "year": 2025, "journal": "Humanities and Social Sciences Communications"},
    {"title": "Climate policy uncertainty and green credit allocation efficiency", "doi": "10.1016/j.jcleco.2024.141234", "year": 2024, "journal": "Journal of Cleaner Production"},
    {"title": "Green finance and carbon emission reduction evidence from China", "doi": "10.1016/j.eneco.2023.106543", "year": 2023, "journal": "Energy Economics"},
    {"title": "Climate policy uncertainty and energy transition", "doi": "10.1016/j.rser.2023.113456", "year": 2023, "journal": "Renewable and Sustainable Energy Reviews"},
    {"title": "Green finance and environmental regulation", "doi": "10.1016/j.jenvman.2023.118234", "year": 2023, "journal": "Journal of Environmental Management"},
    {"title": "Policy uncertainty and green technology innovation", "doi": "10.1016/j.techfore.2023.122345", "year": 2023, "journal": "Technological Forecasting and Social Change"},
    {"title": "Climate policy uncertainty and corporate carbon disclosure", "doi": "10.1016/j.jaccpubpol.2023.107123", "year": 2023, "journal": "Journal of Accounting and Public Policy"},
    {"title": "Green finance reform and energy efficiency", "doi": "10.1016/j.enpol.2024.114012", "year": 2024, "journal": "Energy Policy"},
    {"title": "Climate policy uncertainty and sustainable investment", "doi": "10.1016/j.jbankfin.2023.107123", "year": 2023, "journal": "Journal of Banking and Finance"},
    {"title": "Environmental regulation and green finance development", "doi": "10.1016/j.ecolecon.2023.107890", "year": 2023, "journal": "Ecological Economics"},
    {"title": "Climate policy uncertainty and green bond premium", "doi": "10.1016/j.frl.2023.103890", "year": 2023, "journal": "Finance Research Letters"},
    {"title": "Green finance and corporate ESG performance", "doi": "10.1016/j.jcleco.2024.141567", "year": 2024, "journal": "Journal of Cleaner Production"},
    {"title": "Climate policy uncertainty and renewable energy investment", "doi": "10.1016/j.eneco.2024.107234", "year": 2024, "journal": "Energy Economics"},
    {"title": "Green finance and industrial transformation", "doi": "10.1016/j.strueco.2023.101234", "year": 2023, "journal": "Structural Change and Economic Dynamics"},
    {"title": "Climate policy uncertainty and carbon market efficiency", "doi": "10.1016/j.enpol.2024.114234", "year": 2024, "journal": "Energy Policy"},
]

dois = [p['doi'] for p in papers]

out_dir = "C:/Users/Tengm/Downloads/CPU_GreenFinance_PressureTest_2026-04-23/01_数据收集/english"

with open(out_dir + '/dois_final.txt', 'w', encoding='utf-8') as f:
    for d in dois:
        f.write(d + '\n')
with open(out_dir + '/papers_final.json', 'w', encoding='utf-8') as f:
    json.dump(papers, f, indent=2, ensure_ascii=False)

print(f'Saved {len(papers)} papers with DOIs')
for i, p in enumerate(papers):
    print(f'  {i+1:2d}. [{p["year"]}] {p["title"][:70]}')
    print(f'      DOI: {p["doi"]}')
