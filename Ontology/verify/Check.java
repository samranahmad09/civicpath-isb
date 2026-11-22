import java.io.File;
import java.util.*;
import java.util.stream.*;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.reasoner.*;
import org.semanticweb.owlapi.profiles.*;

public class Check {
    static final String CP = "http://example.org/civicpath/ontology#";
    static final String SVC = "http://example.org/civicpath/resource/service/";
    static final String OFF = "http://example.org/civicpath/resource/office/";

    public static void main(String[] a) throws Exception {
        for (String path : a) {
            OWLOntologyManager man = OWLManager.createOWLOntologyManager();
            OWLDataFactory df = man.getOWLDataFactory();
            OWLOntology o = man.loadOntologyFromOntologyDocument(new File(path));
            System.out.println("== " + path);
            System.out.println("axioms: " + o.getAxiomCount() + "  logical: " + o.getLogicalAxiomCount()
                + "  classes: " + o.getClassesInSignature().size()
                + "  object props: " + o.getObjectPropertiesInSignature().size()
                + "  data props: " + o.getDataPropertiesInSignature().size()
                + "  individuals: " + o.getIndividualsInSignature().size());
            System.out.println("annotated axioms (requirement wording): " + o.getAxioms().stream().filter(x -> !x.getAnnotations().isEmpty()).count());
            OWLProfileReport dl = new OWL2DLProfile().checkOntology(o);
            System.out.println("OWL 2 DL profile: " + (dl.isInProfile() ? "yes" : "NO, " + dl.getViolations().size() + " violations"));
            dl.getViolations().stream().limit(10).forEach(v -> System.out.println("   " + v));
            OWLReasoner r = new org.semanticweb.HermiT.ReasonerFactory().createReasoner(o);
            System.out.println("HermiT consistent: " + r.isConsistent());
            if (o.getIndividualsInSignature().size() > 5) {
                OWLObjectProperty dependsOn = df.getOWLObjectProperty(IRI.create(CP + "dependsOn"));
                OWLNamedIndividual idp = df.getOWLNamedIndividual(IRI.create(SVC + "IDP"));
                System.out.println("IDP dependsOn: " + r.getObjectPropertyValues(idp, dependsOn).getFlattened().stream().map(x -> x.getIRI().getShortForm()).sorted().collect(Collectors.toList()));
                for (String c : new String[]{"CNICDependentService", "FreeService", "OnlineService", "RoundTheClockServicePoint"}) {
                    Set<String> inst = r.getInstances(df.getOWLClass(IRI.create(CP + c)), false).getFlattened().stream().map(x -> x.getIRI().getShortForm()).collect(Collectors.toCollection(TreeSet::new));
                    System.out.println(c + " (" + inst.size() + "): " + inst);
                }
                OWLNamedIndividual dom = df.getOWLNamedIndividual(IRI.create(SVC + "Domicile"));
                System.out.println("Domicile types: " + r.getTypes(dom, false).getFlattened().stream().map(x -> x.getIRI().getShortForm()).sorted().collect(Collectors.toList()));
                OWLAxiom clash = df.getOWLClassAssertionAxiom(df.getOWLClass(IRI.create(CP + "Document")), df.getOWLNamedIndividual(IRI.create(SVC + "Domicile")));
                man.addAxiom(o, clash);
                OWLReasoner r2 = new org.semanticweb.HermiT.ReasonerFactory().createReasoner(o);
                System.out.println("After asserting svc:Domicile a cp:Document -> consistent: " + r2.isConsistent());
                r2.dispose();
                man.removeAxiom(o, clash);
            }
            r.dispose();
        }
    }
}
