---
license: cc-by-4.0
---
#PhishLing-ES: Phishing Linguistic Analysis Corpus

##Dataset Description 
#PhishingLing-ES is a small but detailed corpus of 25 spam and phishing e-mails targeting Mexican users, collected between June and July 2026. 
#This started as a personal annotation exercise by a linguistics student curious about the language patterns in her spam folder. Each email was manually annotated with linguistic criteria including register, character manipulation, risk level, and shared infrastructure notes. 
#Some entries include web forensic observations from source code inspection. #The dataset is in Spanish and English. Currently a work in progress. Contributions and feedback are welcome.

##Dataset Structure 
#ID: unique identifier for each email. 
#Fecha: date received. 
#Asunto: Heading of the email. 
#Nombre remitente: Name of the company or person sending the email. 
#Dominio remitente: URL links sent through the body of the emails. 
#Patrón de remitente: Email addresses linked to the domain and sender. 
#Tipo de engaño: type of phishing/spam strategy. 
#Estrategia de urgencia: Estrategy to convince the receiver. 
#Manipulación de caracteres: Usage of unicode or emoji manipulation detected. 
#Registro lingüístico: Linguistic register, from formal to informal. 
#Personalización: The email includes personal information, main domain of the email, or none at all. 
#Idioma: Language: ESP or EN. 
#Dominio coherente con marca: The URL or email ending are related to the sender. 
#Notas lingüísticas: Linguistic analysis of the email bodies and information. 
#Veredicto final: final classification. #Infraestructura compartida: URL support and pattern recognition. 
#Riesgo: Different levels of risks. From lower to extreme.

##Key Findings 
#The most important findings around the anaylisis: 
#1. quizquestarena.com identifies as active phishing relay infrastructura across 10 emails. 
#2. Progression from low to extreme sophistication documented within the same collection period. 
#3. LLM camouflage patterns detected across multiple emails. 
#4. Three shared infrastructure clusters identified: quizquestarena, norivar, leadgenios.

##Limitations 
#Small sample size. Single collector and potential bias. Corpus in active expansion.

##Citation
#If you use this dataset in your research, please cite it as: Mendoza Balderas, D. P. (2026)- PhishLing-ES. HuggingFace Datasets.

##Contact and contributions
#Found an interesting email? Want to contribute to the corpus or give feedback? Find me on LinkedIn or GitHub. Links in my profile.