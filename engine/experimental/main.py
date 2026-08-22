from pathlib import Path
import shutil

from sentence_transformers import (
    SentenceTransformer
)

from engine.ocr.ocr_processor import OCRProcessor

from engine.experimental.classification.embedding_classifier import (
    EmbeddingClassifier
)

from engine.experimental.classification.document_type_classifier import (
    DocumentTypeClassifier
)

from engine.experimental.segmentation.document_boundary_detector import (
    DocumentBoundaryDetector
)

from engine.experimental.topicing.semantic_topic_extractor import (
    SemanticTopicExtractor
)

from engine.experimental.organizer.page_organizer import (
    PageOrganizer
)

from engine.experimental.pdf.pdf_batch_generator import (
    PDFBatchGenerator
)

from engine.experimental.exporters.metadata_exporter import (
    MetadataExporter
)

from engine.experimental.reporting.report_generator import (
    ReportGenerator
)

from engine.experimental.embeddings.document_embedding_generator import (
    DocumentEmbeddingGenerator
)

from engine.experimental.embeddings.similarity import (
    cosine_similarity
)

from engine.experimental.clustering.document_clusterer import (
    DocumentClusterer
)

from engine.experimental.clustering.cluster_namer import (
    ClusterNamer
)


def main(config_path: str = None):

    processor = OCRProcessor()

    pages = processor.process_directory(
        "data/temp"
    )

    print("Loading embedding model...")

    model = SentenceTransformer(
        "all-MiniLM-L6-v2"
    )

    print("Embedding model loaded.")

    embedding_generator = (
        DocumentEmbeddingGenerator(
            model=model
        )
    )

    subject_classifier = (
        EmbeddingClassifier(
            model=model,
            config_path=config_path,
        )
    )

    document_classifier = (
        DocumentTypeClassifier()
    )

    detector = DocumentBoundaryDetector(
        model=model
    )

    semantic_extractor = (
        SemanticTopicExtractor()
    )

    groups = detector.detect(pages)

    for group_index, group in enumerate(
        groups, start=1
    ):

        combined_text = "\n".join(
            page.ocr_text
            for page in group.pages
        )

        group.raw_text = combined_text

        subject, subject_scores = (
            subject_classifier.classify(
                combined_text
            )
        )

        group.subject = subject

        group.subject_confidence = (
            max(subject_scores.values())
        )

        document_type, doc_scores = (
            document_classifier.classify(
                combined_text
            )
        )

        group.document_type = document_type

        group.document_type_confidence = (
            max(doc_scores.values())
        )

        topics = (
            semantic_extractor.extract(
                combined_text
            )
        )

        group.topics = topics

        group.keyphrases = topics

        embedding = (
            embedding_generator.generate(
                combined_text
            )
        )

        group.embedding = embedding.tolist()

        for page in group.pages:

            page.subject = group.subject

            page.subject_confidence = (
                group.subject_confidence
            )

            page.document_type = (
                group.document_type
            )

            page.document_type_confidence = (
                group.document_type_confidence
            )

        page_numbers = [
            p.page_number
            for p in group.pages
        ]

        print()

        print(
            f"  Document Group {group_index}"
        )

        print()

        print(
            "  Pages:"
        )

        print(
            f"  {page_numbers}"
        )

        print()

        print(
            "  Subject:"
        )

        print(
            f"  {group.subject}"
        )

        print(
            f"  Confidence: "
            f"{group.subject_confidence}"
        )

        print()

        print(
            "  Type:"
        )

        print(
            f"  {group.document_type}"
        )

        print(
            f"  Type Confidence: "
            f"{group.document_type_confidence}"
        )

        if group.topics:

            print()

            print(
                "  Topics:"
            )

            for topic, _ in group.topics:

                print(f"  {topic}")

        if group.keyphrases:

            print()

            print(
                "  Keyphrases:"
            )

            for phrase, _ in (
                group.keyphrases
            ):

                print(f"  {phrase}")

    print()

    print("Similarity Analysis:")
    print()
    for i, group in enumerate(groups):
        similarities = []
        for j, other in enumerate(groups):
            if i == j:
                continue
            score = cosine_similarity(
                group.embedding,
                other.embedding,
            )
            similarities.append((j + 1, score))
        similarities.sort(
            key=lambda x: x[1],
            reverse=True,
        )
        top3 = similarities[:3]
        print(
            f"  Document Group {i + 1}"
        )
        print()
        print(
            "    Most Similar:"
        )
        print()
        for group_id, score in top3:
            print(
                f"      Group {group_id}"
            )
            print(
                f"      Similarity: "
                f"{score:.2f}"
            )
            print()
    clusterer = DocumentClusterer()

    groups = clusterer.cluster(groups)

    namer = ClusterNamer()

    groups = namer.name_clusters(groups)

    print()

    cluster_ids = sorted(
        set(
            g.cluster_id
            for g in groups
        )
    )

    for cluster_id in cluster_ids:

        cluster_groups = [
            g for g in groups
            if g.cluster_id == cluster_id
        ]

        name = (
            cluster_groups[0].cluster_name
        )

        group_numbers = [
            i + 1
            for i, g in enumerate(groups)
            if g.cluster_id == cluster_id
        ]

        print(
            "--------------------------------"
            "------------------"
        )

        print()

        print(
            f"  Cluster {cluster_id}"
        )

        print()

        print(
            "  Name:"
        )

        print(
            f"  {name}"
        )

        print()

        print(
            "  Groups:"
        )

        for gn in group_numbers:

            print(f"  {gn}")

        print()

    print(
        "--------------------------------"
        "------------------"
    )

    for page in pages:

        print(
            f"  Page {page.page_number}"
            f" -> {page.subject}"
        )

    # Export metadata

    MetadataExporter.export_pages(
        pages,
        "data/output/pages.json"
    )

    # Organize pages

    sorted_dir = Path(
        "data/output/sorted"
    )

    if sorted_dir.exists():

        shutil.rmtree(
            sorted_dir
        )

    organizer = PageOrganizer()

    organizer.organize(
        pages,
        "data/output/sorted"
    )

    # Generate PDFs

    pdf_dir = Path(
        "data/output/pdfs"
    )

    if pdf_dir.exists():

        shutil.rmtree(
            pdf_dir
        )

    batch_generator = (
        PDFBatchGenerator()
    )

    batch_generator.generate_all(
        "data/output/sorted",
        "data/output/pdfs"
    )

    # Generate report

    report_generator = (
        ReportGenerator()
    )

    report_generator.generate(
        pages,
        groups,
        "data/output/report.json"
    )

    print()

    print(
        "Metadata exported to "
        "data/output/pages.json"
    )

    print(
        "Pages organized in "
        "data/output/sorted"
    )

    print(
        "PDFs generated in "
        "data/output/pdfs"
    )

    print(
        "Report generated in "
        "data/output/report.json"
    )


if __name__ == "__main__":
    main()
