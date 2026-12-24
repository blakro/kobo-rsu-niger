import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import org.javarosa.core.model.*;
import org.javarosa.core.model.data.*;
import org.javarosa.core.model.data.helper.Selection;
import org.javarosa.core.model.instance.*;
import org.javarosa.core.reference.*;
import org.javarosa.core.services.PropertyManager;
import org.javarosa.form.api.*;
import org.javarosa.xform.util.XFormUtils;
import org.opendatakit.validate.StubPropertyManager;

/**
 * Joue une interview complète dans JavaRosa, le moteur d'ODK Collect et de
 * KoboCollect, livré avec pyxform dans ODK_Validate.jar. Appelé par
 * test_formulaire.py.
 *
 *   java -cp ODK_Validate.jar JoueFormulaire.java formulaire.xml dossier_media reponses.txt
 *
 * reponses.txt : « question=valeur », ou « membres.2.question=valeur » pour un
 * membre précis ; « !question=valeur » vérifie que le formulaire refuse la valeur.
 *
 * Sortie : « question … » et « note … » pour ce que voit l'agent, « refus … »
 * pour les valeurs refusées, « valeur … » pour le contenu de la fiche à la fin.
 */
public class JoueFormulaire {

    public static void main(String[] args) throws Exception {
        PrintStream sortie = new PrintStream(System.out, true, "UTF-8");
        Map<String, String> reponses = new HashMap<>(), aRefuser = new HashMap<>();
        for (String ligne : Files.readAllLines(Paths.get(args[2]), StandardCharsets.UTF_8)) {
            if (ligne.isEmpty()) continue;
            boolean refus = ligne.startsWith("!");
            String[] paire = ligne.substring(refus ? 1 : 0).split("=", 2);
            (refus ? aRefuser : reponses).put(paire[0], paire[1]);
        }

        servirFichiersMedia(Paths.get(args[1]));
        PropertyManager.setPropertyManager(new StubPropertyManager());
        FormDef formulaire = XFormUtils.getFormFromInputStream(new FileInputStream(args[0]));
        formulaire.initialize(true, new InstanceInitializationFactory());
        FormEntryModel modele = new FormEntryModel(formulaire);
        FormEntryController saisie = new FormEntryController(modele);

        int evenement;
        while ((evenement = saisie.stepToNextEvent()) != FormEntryController.EVENT_END_OF_FORM) {
            if (evenement != FormEntryController.EVENT_QUESTION) continue;
            FormEntryPrompt question = modele.getQuestionPrompt();
            String nom = nomComplet(question.getIndex().getReference());
            if (question.isReadOnly()) {
                sortie.println("note " + nom);
                continue;
            }
            List<SelectChoice> choix = question.getSelectChoices();
            sortie.println("question " + nom + (choix == null ? "" : " " + choix.size() + " choix"));

            if (aRefuser.containsKey(nom)) {
                int etat = saisie.answerQuestion(convertir(question, aRefuser.get(nom)), true);
                if (etat != FormEntryController.ANSWER_CONSTRAINT_VIOLATED)
                    throw new IllegalStateException(nom + " accepte " + aRefuser.get(nom));
                sortie.println("refus " + nom);
            }
            String reponse = reponses.get(nom);
            if (reponse == null) reponse = reponses.get(nom.substring(nom.lastIndexOf('.') + 1));
            int etat = saisie.answerQuestion(reponse == null ? null : convertir(question, reponse), true);
            if (etat != FormEntryController.ANSWER_OK)
                throw new IllegalStateException(nom + " : réponse refusée ou absente : " + reponse);
        }
        ecrire(formulaire.getMainInstance().getRoot(), "", sortie);
    }

    static String nomComplet(TreeReference r) {
        for (int i = 0; i < r.size(); i++)
            if (r.getName(i).equals("membres"))
                return "membres." + (r.getMultiplicity(i) + 1) + "." + r.getNameLast();
        return r.getNameLast();
    }

    static IAnswerData convertir(FormEntryPrompt question, String v) {
        List<SelectChoice> choix = question.getSelectChoices();
        if (choix != null) {
            List<Selection> retenus = new ArrayList<>();
            for (String code : v.split(" "))
                retenus.add(choix.stream().filter(c -> c.getValue().equals(code)).findFirst()
                        .orElseThrow(() -> new IllegalArgumentException("choix absent : " + code)).selection());
            return question.getControlType() == Constants.CONTROL_SELECT_ONE
                    ? new SelectOneData(retenus.get(0)) : new SelectMultiData(retenus);
        }
        switch (question.getDataType()) {
            case Constants.DATATYPE_INTEGER: return new IntegerData(Integer.parseInt(v));
            case Constants.DATATYPE_DECIMAL: return new DecimalData(Double.parseDouble(v));
            case Constants.DATATYPE_DATE: return new DateData(java.sql.Date.valueOf(v));
            case Constants.DATATYPE_GEOPOINT:
                return new GeoPointData(Arrays.stream(v.split(" ")).mapToDouble(Double::parseDouble).toArray());
            default: return new StringData(v);
        }
    }

    static void ecrire(TreeElement noeud, String prefixe, PrintStream sortie) {
        for (int i = 0; i < noeud.getNumChildren(); i++) {
            TreeElement enfant = noeud.getChildAt(i);
            if (enfant.getMult() < 0) continue;  // gabarit du groupe répété
            if (enfant.getNumChildren() > 0)
                ecrire(enfant, enfant.getName().equals("membres")
                        ? "membres." + (enfant.getMult() + 1) + "." : prefixe, sortie);
            else if (enfant.getValue() != null)
                sortie.println("valeur " + prefixe + enfant.getName() + "="
                        + enfant.getValue().uncast().getString());
        }
    }

    /** Fait lire communes.csv dans le dossier donné, comme sur le téléphone. */
    static void servirFichiersMedia(Path dossier) {
        ReferenceManager.instance().addReferenceFactory(
                new PrefixedRootFactory(new String[]{"file-csv", "file"}) {
            protected Reference factory(String nom, String uri) {
                Path fichier = dossier.resolve(nom.replaceFirst("^/", ""));
                return new Reference() {
                    public boolean doesBinaryExist() { return Files.exists(fichier); }
                    public InputStream getStream() throws IOException { return Files.newInputStream(fichier); }
                    public String getURI() { return uri; }
                    public String getLocalURI() { return fichier.toString(); }
                    public boolean isReadOnly() { return true; }
                    public OutputStream getOutputStream() { return null; }
                    public void remove() { }
                    public Reference[] probeAlternativeReferences() { return new Reference[0]; }
                };
            }
        });
    }
}
