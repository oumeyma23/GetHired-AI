# 🧪 Guide de Test OCR

## ✅ Prérequis

Le serveur FastAPI doit être démarré:
```powershell
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Vérifiez que l'API est disponible: http://127.0.0.1:8000/health

---

## 📋 Méthodes de Test

### **Méthode 1: Script Python (Recommandé)**

Utilisez le script `test_ocr.py` fourni:

```powershell
# Tester avec un PDF
python test_ocr.py "all-domains/05f790da-97ed-4b1f-ad11-d307ba90d8f7.pdf"

# Tester avec un autre PDF
python test_ocr.py "it-domain/any-resume.pdf"
```

**Avantages:**
- Affichage formaté et coloré des résultats
- Gestion automatique des erreurs
- Résumé clair de l'extraction

---

### **Méthode 2: PowerShell avec Invoke-RestMethod**

```powershell
# Tester avec un PDF
$file = "all-domains/05f790da-97ed-4b1f-ad11-d307ba90d8f7.pdf"
$response = Invoke-RestMethod -Uri "http://127.0.0.1:8000/extract" `
    -Method Post `
    -Form @{file = Get-Item $file} `
    -ContentType "multipart/form-data"

# Afficher les résultats
$response | ConvertTo-Json -Depth 10
```

---

### **Méthode 3: cURL**

```powershell
# Tester avec un PDF
curl -X POST "http://127.0.0.1:8000/extract" `
     -F "file=@all-domains/05f790da-97ed-4b1f-ad11-d307ba90d8f7.pdf"
```

---

### **Méthode 4: Interface Interactive Swagger**

1. Ouvrir dans le navigateur: http://127.0.0.1:8000/docs
2. Cliquer sur `/extract` → **Try it out**
3. Choisir un fichier (PDF ou image)
4. Cliquer sur **Execute**
5. Voir les résultats dans la section "Response body"

---

### **Méthode 5: Python requests (script personnalisé)**

```python
import requests

# Envoyer un PDF
with open("all-domains/05f790da-97ed-4b1f-ad11-d307ba90d8f7.pdf", "rb") as f:
    response = requests.post(
        "http://127.0.0.1:8000/extract",
        files={"file": f}
    )

# Afficher les résultats
if response.status_code == 200:
    data = response.json()
    print(f"Nom: {data.get('Nom')}")
    print(f"Langue: {data.get('Langue')}")
    print(f"Compétences: {data.get('Compétences')}")
    print(f"Certifications: {data.get('Certifications')}")
else:
    print(f"Erreur: {response.text}")
```

---

## 📊 Exemples de Résultats Attendus

### Exemple de réponse JSON:

```json
{
  "Nom": "Jean Dupont",
  "Compétences": [
    "Python",
    "FastAPI",
    "Docker",
    "PostgreSQL",
    "React"
  ],
  "Certifications": [
    "AWS Certified Solutions Architect",
    "PMP",
    "Scrum Master"
  ],
  "Expériences": [
    "Développeur Senior chez TechCorp - 2020-2023",
    "Lead Developer chez StartupXYZ - 2018-2020"
  ],
  "Langue": "fr",
  "Emails": [
    "jean.dupont@example.com"
  ],
  "Liens": [
    "https://linkedin.com/in/jeandupont",
    "https://github.com/jdupont"
  ]
}
```

---

## 🔍 Tests par Type de Fichier

### PDFs
```powershell
python test_ocr.py "all-domains/05f790da-97ed-4b1f-ad11-d307ba90d8f7.pdf"
```

### Images (PNG, JPG, etc.)
```powershell
python test_ocr.py "resources/sample-resume.png"
```

---

## ⚙️ Endpoints Disponibles

| Endpoint | Méthode | Description |
|----------|---------|-------------|
| `/health` | GET | Vérifier que l'API fonctionne |
| `/extract` | POST | Extraire les informations d'un CV (PDF ou image) |
| `/docs` | GET | Documentation interactive (Swagger UI) |
| `/redoc` | GET | Documentation alternative (ReDoc) |

---

## 🐛 Dépannage

### Erreur: "Connection refused"
➡️ Le serveur n'est pas démarré. Lancez:
```powershell
uvicorn app:app --reload
```

### Erreur: "Tesseract not found"
➡️ Installez Tesseract OCR ou vérifiez le chemin dans `app.py` (ligne 22-24)

### Résultats vides ou incomplets
➡️ Vérifiez que les langues Tesseract sont installées:
- `eng` (anglais)
- `fra` (français)
- `chi_sim` (chinois simplifié)
- `chi_tra` (chinois traditionnel)

### Erreur: "Module 'spacy' has no attribute..."
➡️ Installez les modèles spaCy:
```powershell
python -m spacy download en_core_web_md
python -m spacy download fr_core_news_md
```

---

## 📈 Test de Performance

Pour tester plusieurs fichiers d'un coup:

```powershell
# Tester les 5 premiers PDFs
Get-ChildItem "all-domains/*.pdf" | Select-Object -First 5 | ForEach-Object {
    Write-Host "`n=== Test de $($_.Name) ===" -ForegroundColor Cyan
    python test_ocr.py $_.FullName
}
```

---

## 💡 Conseils

1. **Commencez simple**: Testez d'abord avec `/health` pour vérifier que l'API répond
2. **Utilisez Swagger**: L'interface `/docs` est idéale pour tester rapidement
3. **Vérifiez les logs**: Le terminal où tourne uvicorn affiche les erreurs détaillées
4. **Testez différentes langues**: Essayez des CV en français, anglais et chinois
5. **Mesurez les performances**: Notez le temps de traitement pour différents types de fichiers
