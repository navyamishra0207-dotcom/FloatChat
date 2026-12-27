from pathlib import Path
import audit_fifty as audit
audit.D=Path('reports/interview_ranges')
audit.questions="""Where in the water column is nitrate between 10 and 25 µmol/kg in the Arabian Sea in 2024?
1|What about the Bay of Bengal?
Compare mean dissolved oxygen between depths of 100 and 300 metres in both seas in 2024.
3|Now use 300–500 m instead.
At what depths is salinity between 34 and 35 PSU while temperature is between 20 and 25 °C in the Bay of Bengal in 2023?
How many months in 2024 had NOAA SST between 28 and 30 degrees in the Arabian Sea?
Why does salinity affect the mixed layer in the Bay of Bengal? Cite scientific evidence.
What is an Argo float and how does it measure temperature?
Can you predict how oxygen at 300 m will change in the Arabian Sea in 2030?
Which was warmer in May 2023 at 30 m, the Arabian Sea or the Bay of Bengal?
10|Can you show me a graph of that?
10|What about November instead?
At which pressures was oxygen saturation between 40% and 70% in the Arabian Sea in 2024?
13|Now give me depth instead.
Find the mean pH between 50 and 200 dbar in the Bay of Bengal in 2021.
At what depths does dissolved oxygen range from 2 to 5 mg/L in the Arabian Sea?
What is the median depth of water with a temperature of 15 to 18°C in both regions during 2022?
How many distinct floats measured salinity between 34 and 36 PSU in 2023 in the Arabian Sea?
At what depths does nitrate reach 10 to 30 µmol/kg in the Bay of Bengal?
How many profiles have mixed layer depth between 20 and 50 metres in the Arabian Sea in 2024?""".splitlines()
if __name__=='__main__':audit.main()
