"""BDS4/BDS8 PCM-rate and DSD conversion compatibility policy."""
DSD_PCM_RATE_MAP={2822400:192000,5644800:384000,11289600:768000,22579200:1536000}
def validate_profile_rate(osr:int,pcm_sample_rate:int)->None:
    if not isinstance(pcm_sample_rate,int) or isinstance(pcm_sample_rate,bool) or pcm_sample_rate<=0:
        raise ValueError("PCM sample rate must be a positive integer")
    if osr==32:
        if not 44100<=pcm_sample_rate<=96000: raise ValueError("BDS4 requires ordinary PCM from 44.1 through 96 kHz")
    elif osr!=64: raise ValueError("BDS profile OSR must be 32 (BDS4) or 64 (BDS8)")
def required_profile(pcm_sample_rate:int,source_kind:str="pcm")->str:
    if not isinstance(pcm_sample_rate,int) or isinstance(pcm_sample_rate,bool) or pcm_sample_rate<=0:
        raise ValueError("PCM sample rate must be a positive integer")
    if source_kind not in ("pcm","dsd"): raise ValueError("source_kind must be pcm or dsd")
    return "BDS8" if source_kind=="dsd" or pcm_sample_rate<44100 or pcm_sample_rate>96000 else "BDS4"
def dsd_to_pcm_rate(native_dsd_rate:int)->int:
    try: return DSD_PCM_RATE_MAP[native_dsd_rate]
    except (KeyError,TypeError): raise ValueError("unsupported native DSD rate; expected DSD64/128/256/512 rates") from None
def validate_pcm_precision(bit_depth:int)->None:
    if bit_depth not in (16,24): raise ValueError("BDS1 v1 currently supports 16-bit or 24-bit PCM precision")
