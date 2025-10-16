import requests
import sys
from pathlib import Path

def test_ocr_api(file_path: str, api_url: str = "http://127.0.0.1:8000/extract"):
    """
    Teste l'API OCR avec un fichier PDF ou image.
    
    Args:
        file_path: Chemin vers le fichier à tester
        api_url: URL de l'API (par défaut: http://127.0.0.1:8000/extract)
    """
    file_path = Path(file_path)
    
    if not file_path.exists():
        print(f"❌ Erreur: Le fichier '{file_path}' n'existe pas")
        return
    
    print(f"📄 Test de l'OCR sur: {file_path.name}")
    print(f"🔗 API: {api_url}\n")
    
    # Préparer le fichier
    with open(file_path, 'rb') as f:
        files = {'file': (file_path.name, f, 'application/octet-stream')}
        
        try:
            # Envoyer la requête
            print("⏳ Envoi de la requête...")
            response = requests.post(api_url, files=files, timeout=30)
            
            # Vérifier la réponse
            if response.status_code == 200:
                print("✅ Succès!\n")
                result = response.json()
                
                # Afficher les résultats
                print("=" * 60)
                print("RÉSULTATS DE L'EXTRACTION")
                print("=" * 60)
                print(f"Nom:            {result.get('Nom', 'Non détecté')}")
                print(f"Langue:         {result.get('Langue', 'N/A')}")
                print(f"\n📧 Emails:      {', '.join(result.get('Emails', [])) or 'Aucun'}")
                print(f"🔗 Liens:       {', '.join(result.get('Liens', [])) or 'Aucun'}")
                print(f"\n💼 Compétences ({len(result.get('Compétences', []))}):")
                for skill in result.get('Compétences', [])[:10]:
                    print(f"  • {skill}")
                if len(result.get('Compétences', [])) > 10:
                    print(f"  ... et {len(result.get('Compétences', [])) - 10} autres")
                
                print(f"\n📜 Certifications ({len(result.get('Certifications', []))}):")
                for cert in result.get('Certifications', [])[:10]:
                    print(f"  • {cert}")
                if len(result.get('Certifications', [])) > 10:
                    print(f"  ... et {len(result.get('Certifications', [])) - 10} autres")
                
                print(f"\n🏢 Expériences ({len(result.get('Expériences', []))}):")
                for exp in result.get('Expériences', [])[:5]:
                    print(f"  • {exp[:100]}...")
                if len(result.get('Expériences', [])) > 5:
                    print(f"  ... et {len(result.get('Expériences', [])) - 5} autres")
                
                print("=" * 60)
            else:
                print(f"❌ Erreur HTTP {response.status_code}")
                print(f"Message: {response.text}")
                
        except requests.exceptions.ConnectionError:
            print("❌ Erreur: Impossible de se connecter à l'API")
            print("Assurez-vous que le serveur est démarré avec: uvicorn app:app --reload")
        except requests.exceptions.Timeout:
            print("❌ Erreur: Timeout (l'OCR prend trop de temps)")
        except Exception as e:
            print(f"❌ Erreur inattendue: {e}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_ocr.py <chemin_fichier>")
        print("\nExemples:")
        print('  python test_ocr.py "all-domains/resume1.pdf"')
        print('  python test_ocr.py "it-domain/cv_tech.pdf"')
        sys.exit(1)
    
    test_ocr_api(sys.argv[1])
