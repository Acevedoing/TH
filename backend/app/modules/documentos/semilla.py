from app.modules.documentos.models import CategoriaDocumento as Cat

# (codigo, nombre, categoria, es_sensible, controla_vencimiento, titular_puede_cargar)
TIPOS_DOCUMENTO = [
    ("HV", "Hoja de vida", Cat.HOJA_VIDA, False, False, True),
    ("CED", "Documento de identidad", Cat.IDENTIFICACION, False, False, True),
    ("TIT", "Título o certificado académico", Cat.ACADEMICO, False, False, True),
    ("CEL", "Certificado laboral anterior", Cat.EXPERIENCIA, False, False, True),
    ("ANT", "Certificado de antecedentes", Cat.ANTECEDENTE, False, False, False),
    ("CTR", "Contrato de trabajo", Cat.CONTRATO, False, False, False),
    ("OSI", "Otrosí", Cat.CONTRATO, False, False, False),
    ("POL", "Política o reglamento", Cat.POLITICA, False, False, False),
    ("LCO", "Licencia de conducción", Cat.LICENCIA, False, True, True),
    ("CAP", "Certificado de capacitación externa", Cat.FORMACION, False, True, True),
    ("EMO", "Concepto de aptitud médica ocupacional", Cat.SST, True, True, False),
    ("INC", "Soporte de incapacidad", Cat.INCAPACIDAD, True, False, True),
    ("OTR", "Otro documento", Cat.OTRO, False, False, False),
]  # fmt: skip
