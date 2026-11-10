from pathlib import Path
import sys

# Permet d'importer le moteur vidéo situé à la racine du projet JARVIS
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from jarvis_video_v1 import VideoProject, Scene


# Création du projet vidéo
project = VideoProject(
    title="Le poulpe : l'extraterrestre des océans"
)

# Les scènes de notre première vidéo
project.add_scene(Scene(
    title="Accroche",
    duration_s=6,
    narration="Le poulpe est peut-être l'un des animaux les plus incroyables de notre planète.",
    caption="Le poulpe est incroyable !"
))

project.add_scene(Scene(
    title="Trois cœurs",
    duration_s=7,
    narration="Saviez-vous qu'il possède trois cœurs ? Deux envoient le sang vers les branchies, et le troisième vers le reste du corps.",
    caption="Il possède 3 cœurs !"
))

project.add_scene(Scene(
    title="Du sang bleu",
    duration_s=6,
    narration="Et ce n'est pas tout : son sang est bleu, grâce à une molécule appelée hémocyanine.",
    caption="Son sang est bleu !"
))

project.add_scene(Scene(
    title="Une intelligence surprenante",
    duration_s=8,
    narration="Le poulpe est aussi très intelligent. Il peut résoudre des problèmes, ouvrir des récipients et apprendre en observant.",
    caption="Un animal très intelligent"
))

project.add_scene(Scene(
    title="Le camouflage",
    duration_s=8,
    narration="Mais son talent le plus spectaculaire est peut-être le camouflage. Il peut modifier sa couleur et sa texture pour se fondre dans son environnement.",
    caption="Un camouflage incroyable"
))

project.add_scene(Scene(
    title="Conclusion",
    duration_s=6,
    narration="Trois cœurs, du sang bleu et une intelligence étonnante : le poulpe ressemble vraiment à un extraterrestre venu des océans.",
    caption="Incroyable, mais vrai !"
))


# Enregistrement de la timeline
output_path = Path(__file__).parent / "poulpe_timeline.json"
project.save_manifest(output_path)

print("=" * 60)
print("JARVIS CONTENT - PROJET POULPE")
print("=" * 60)
print(f"Titre : {project.title}")
print(f"Durée totale : {project.duration_s} secondes")
print(f"Nombre de scènes : {len(project.scenes)}")
print(f"Timeline créée : {output_path}")
print("=" * 60)