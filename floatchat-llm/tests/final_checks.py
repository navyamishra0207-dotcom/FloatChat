from pathlib import Path
import audit_fifty as audit
audit.D=Path('reports/final_review')
audit.questions="""Compare the temperatures of bay of bengal and arabian sea at 25 meteres depth
1|give me the graph for that
2|Which one is warmer and by how much?
at what dpeth is temperature 15 degree
what is the yearly temperature at dbar 100
Why does the Arabian Sea have an oxygen minimum zone, and how do microbial respiration and ocean circulation contribute to it? Provide scientific citations.
Which months had the highest and lowest average surface temperature in the Bay of Bengal in 2023?
What is the mean salinity in both seas at 50 m in 2024?
8|And at 100?
9|metres
8|How many measurements went into those averages?
Compare average temperature in the Arabian Sea at 50 m and 200 m during 2022.
What is the mean dissolved oxygen at 300 m in the Arabian Sea in 2022?
13|What about 2023?
13|Explain that in plain English
What is the average pH at 100 dbar in the Bay of Bengal in 2021?
What can I ask you?
What is the average temperature at -50 m in the Bay of Bengal?
Predict the Bay of Bengal temperature for 2030.
What is the annual mean SST for the Arabian Sea in 2023 according to NOAA?""".splitlines()
if __name__=='__main__':audit.main()
