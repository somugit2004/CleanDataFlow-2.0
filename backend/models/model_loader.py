import logging
from backend.models.autoencoder import AutoencoderAnomalyDetector
from backend.models.lof import UnsupervisedAnomalyDetector
from backend.models.transformer import TemporalTransformerDetector
from backend.models.cross_attention import TransformerCrossAttentionDetector

logger = logging.getLogger(__name__)

class ModelRegistry:
    def __init__(self):
        logger.info("[MODELS] Loading trained neural and unsupervised models into registry")
        self.autoencoder = AutoencoderAnomalyDetector()
        self.unsupervised = UnsupervisedAnomalyDetector()
        self.temporal_transformer = TemporalTransformerDetector()
        self.cross_attention = TransformerCrossAttentionDetector()

model_registry = ModelRegistry()
