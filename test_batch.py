"""
Script de test en batch pour l'API OCR.
Teste plusieurs fichiers et génère un rapport de performance.
"""
import requests
import time
from pathlib import Path
from typing import Dict, List
import json

API_URL = "http://127.0.0.1:8000/extract"
RESULTS_FILE = "test_results.json"


def test_single_file(file_path: Path) -> Dict:
    """Teste un seul fichier et retourne les métriques."""
    start_time = time.time()
    
    try:
        with open(file_path, 'rb') as f:
            files = {'file': (file_path.name, f, 'application/octet-stream')}
            response = requests.post(API_URL, files=files, timeout=60)
        
        elapsed = time.time() - start_time
        
        if response.status_code == 200:
            result = response.json()
            return {
                "file": str(file_path),
                "status": "success",
                "elapsed_seconds": round(elapsed, 2),
                "langue": result.get("Langue", "unknown"),
                "num_skills": len(result.get("Compétences", [])),
                "num_certs": len(result.get("Certifications", [])),
                "num_experiences": len(result.get("Expériences", [])),
                "num_emails": len(result.get("Emails", [])),
                "num_links": len(result.get("Liens", [])),
                "name_detected": result.get("Nom") is not None,
            }
        else:
            return {
                "file": str(file_path),
                "status": "error",
                "elapsed_seconds": round(elapsed, 2),
                "error": f"HTTP {response.status_code}: {response.text[:200]}"
            }
    
    except Exception as e:
        elapsed = time.time() - start_time
        return {
            "file": str(file_path),
            "status": "error",
            "elapsed_seconds": round(elapsed, 2),
            "error": str(e)
        }


def test_batch(folder: str, max_files: int = 10) -> List[Dict]:
    """Teste plusieurs fichiers d'un dossier."""
    folder_path = Path(folder)
    
    if not folder_path.exists():
        print(f"❌ Le dossier '{folder}' n'existe pas")
        return []
    
    # Trouver les PDFs
    pdf_files = list(folder_path.glob("*.pdf"))[:max_files]
    
    if not pdf_files:
        print(f"❌ Aucun fichier PDF trouvé dans '{folder}'")
        return []
    
    print(f"🧪 Test de {len(pdf_files)} fichiers de '{folder}'...\n")
    
    results = []
    for i, file_path in enumerate(pdf_files, 1):
        print(f"[{i}/{len(pdf_files)}] Test de {file_path.name}... ", end="", flush=True)
        
        result = test_single_file(file_path)
        results.append(result)
        
        if result["status"] == "success":
            print(f"✅ {result['elapsed_seconds']}s - "
                  f"{result['num_skills']} compétences, "
                  f"{result['num_certs']} certifications")
        else:
            print(f"❌ {result['elapsed_seconds']}s - {result.get('error', 'Unknown error')[:50]}")
    
    return results


def generate_report(results: List[Dict]):
    """Génère un rapport de performance."""
    if not results:
        print("\n⚠️ Aucun résultat à afficher")
        return
    
    success = [r for r in results if r["status"] == "success"]
    errors = [r for r in results if r["status"] == "error"]
    
    print("\n" + "=" * 70)
    print("📊 RAPPORT DE TEST")
    print("=" * 70)
    
    print(f"\n✅ Succès: {len(success)}/{len(results)} ({len(success)/len(results)*100:.1f}%)")
    print(f"❌ Erreurs: {len(errors)}/{len(results)} ({len(errors)/len(results)*100:.1f}%)")
    
    if success:
        avg_time = sum(r["elapsed_seconds"] for r in success) / len(success)
        max_time = max(r["elapsed_seconds"] for r in success)
        min_time = min(r["elapsed_seconds"] for r in success)
        
        print(f"\n⏱️ Temps de traitement:")
        print(f"  • Moyen: {avg_time:.2f}s")
        print(f"  • Max: {max_time:.2f}s")
        print(f"  • Min: {min_time:.2f}s")
        
        # Statistiques d'extraction
        total_skills = sum(r["num_skills"] for r in success)
        total_certs = sum(r["num_certs"] for r in success)
        total_exp = sum(r["num_experiences"] for r in success)
        names_detected = sum(1 for r in success if r["name_detected"])
        
        print(f"\n📈 Extraction:")
        print(f"  • Compétences: {total_skills} au total (moy: {total_skills/len(success):.1f} par CV)")
        print(f"  • Certifications: {total_certs} au total (moy: {total_certs/len(success):.1f} par CV)")
        print(f"  • Expériences: {total_exp} au total (moy: {total_exp/len(success):.1f} par CV)")
        print(f"  • Noms détectés: {names_detected}/{len(success)} ({names_detected/len(success)*100:.1f}%)")
        
        # Distribution par langue
        langs = {}
        for r in success:
            lang = r.get("langue", "unknown")
            langs[lang] = langs.get(lang, 0) + 1
        
        print(f"\n🌍 Langues détectées:")
        for lang, count in sorted(langs.items(), key=lambda x: x[1], reverse=True):
            print(f"  • {lang}: {count} CV ({count/len(success)*100:.1f}%)")
    
    if errors:
        print(f"\n❌ Erreurs détaillées:")
        for r in errors[:5]:  # Afficher seulement les 5 premières erreurs
            print(f"  • {Path(r['file']).name}: {r.get('error', 'Unknown')[:80]}")
        if len(errors) > 5:
            print(f"  ... et {len(errors) - 5} autres erreurs")
    
    print("\n" + "=" * 70)
    
    # Sauvegarder les résultats
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\n💾 Résultats sauvegardés dans '{RESULTS_FILE}'")


if __name__ == "__main__":
    import sys
    
    # Vérifier que l'API est disponible
    try:
        response = requests.get("http://127.0.0.1:8000/health", timeout=2)
        if response.status_code != 200:
            print("❌ L'API ne répond pas correctement au /health endpoint")
            print("Démarrez le serveur avec: uvicorn app:app --reload")
            sys.exit(1)
    except requests.exceptions.RequestException:
        print("❌ Impossible de contacter l'API à http://127.0.0.1:8000")
        print("Démarrez le serveur avec: uvicorn app:app --reload")
        sys.exit(1)
    
    print("✅ API disponible\n")
    
    # Dossier à tester
    folder = sys.argv[1] if len(sys.argv) > 1 else "all-domains"
    max_files = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    
    # Lancer les tests
    results = test_batch(folder, max_files)
    
    # Générer le rapport
    generate_report(results)
