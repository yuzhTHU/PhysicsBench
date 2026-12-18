"""Build experimental rediscovery tasks supported by actual blind measurements."""

from .numeric import NumericRediscoveryConstructor
from .research_graph import ExperimentalResearchGraph


class ExperimentalPhysicsConstructor(NumericRediscoveryConstructor):
    discipline = "experimental_physics"
    graph_type = ExperimentalResearchGraph
    judgment_kind = "analysis_judgment"
    reference_program = "analyze.py"
    material_dir = "problem/data"
    measured = True
    research_guide = """
    Record actual pre-inference readings and their provenance as observation nodes. Distinguish independent
    instrument calibration, data selection and measurement uncertainties from the newly inferred law or contrasts.
    Use analysis_judgment for choices of predictors, fit, normalization, exclusions or competing hypotheses that
    the solver should justify. A published plot of inferred quantities is not raw observations for that inference.
    """
    public_guide = """
    Stage all original observed inputs required for the central result, with units, independent calibration and
    uncertainty where available. Either select original data files or faithfully transcribe complete measured values
    from a source table. Never generate plausible surrogate data, digitize a fitted curve as if it were measurements,
    or substitute a computed observable already encoding the answer. Use neutral labels and define instruments and
    experimental conditions without naming the discovered predictors, law, direction or model. When the data
    discriminate only some hypotheses, restrict the question to the distinguishable comparison without inventing
    a law. Supply quantitative deliverables with explicit expected data shape, units and uncertainty conventions.
    """
    derivation_guide = """
    Verify that the package includes the full distinguishable observations, exact extraction and selection,
    units, calibration, and uncertainties. Derive the answer from those observations, explaining competing
    analyses and why the observed contrast identifies the finding. Specify a reproducible analysis and
    uncertainty checks. Raw observations that do not exist cannot be replaced by simulated or inferred values.
    """

    def __init__(self, *, include_data=True, **options):
        super().__init__(include_data=include_data, **options)

    @classmethod
    def get_parser(cls):
        parser = super().get_parser()
        parser.set_defaults(include_data=True)
        return parser
