from decimal import Decimal
import pytest
from app.modules.language.intent import parse,parse_stock_command
from app.modules.language.speech import transcribe,SpeechError
from app.modules.language.evaluate import distance

@pytest.mark.parametrize('text,lang,product,quantity,unit',[
 ('Eradu kg rice matte one litre oil beku','kn','rice','2','kg'),
 ('ಎರಡು ಕೆಜಿ ಅಕ್ಕಿ ಮತ್ತು ಒಂದು ಲೀಟರ್ ಎಣ್ಣೆ ಬೇಕು','kn','rice','2','kg'),
 ('दो किलो चावल और एक लीटर तेल चाहिए','hi','rice','2','kg'),
 ('రెండు కిలో బియ్యం మరియు ఒకటి లీటర్ నూనె కావాలి','te','rice','2','kg'),
 ('२ kg rice','hi','rice','2','kg'),
 ('500 grams wheat flour','en','wheat flour','500','g'),
])
def test_regional_text(text,lang,product,quantity,unit):
    result=parse(text,lang)
    assert not result.clarification
    assert (result.items[0].product,result.items[0].quantity,result.items[0].unit)==(product,Decimal(quantity),unit)

@pytest.mark.parametrize('text',['one kg rice and unknown product','one kg rice and milk','half packet milk','zero kg rice','one kg rice one kg rice','one kg rice ₹0'])
def test_requires_clarification(text):
    assert parse(text).action=='clarification'

def test_stock_draft():
    assert parse_stock_command('add stock 2 kg','kg')['quantity']=='2'
    assert parse_stock_command('check stock','kg')['action']=='check'
    with pytest.raises(ValueError):parse_stock_command('sell 2 kg','pcs')

def test_audio_validation_before_inference():
    with pytest.raises(SpeechError) as e:transcribe(b'','missing')
    assert e.value.status==413

def test_distance():
    assert distance('abc','ac')==1

def test_transcription_adapter(monkeypatch):
    from types import SimpleNamespace
    from app.modules.language import speech
    monkeypatch.setattr(speech,'decode_audio',lambda data:[0]*16000)
    class Model:
        def transcribe(self,*args,**kwargs):
            assert kwargs['vad_filter'] and kwargs['language']=='kn'
            return iter([SimpleNamespace(text=' ಎರಡು ಕೆಜಿ ಅಕ್ಕಿ')]),SimpleNamespace(language='kn',language_probability=1.)
    monkeypatch.setattr(speech,'load_model',lambda path:Model())
    result=speech.transcribe(b'not actual audio','model','kn')
    assert result['requires_review'] and result['language']=='kn'

@pytest.mark.parametrize('text',['-2 kg rice','−2 kg rice','+2 kg rice','-two kg rice','2 kg rice ₹-200','2 kg rice - 1 l oil'])
def test_signed_or_ambiguous_requests_need_clarification(text):
    assert parse(text).action=='clarification'

@pytest.mark.parametrize('text',['.5 kg rice','1/2 kg rice','1 / 2 kg rice','1,000 g rice','0,5 kg rice','2 kg rice ₹1000001','2 kg rice ₹','2 kg rice / 1 l oil','2 kg rice ×','2 kg rice @'])
def test_unsupported_numeric_notation_requires_clarification(text):
    assert parse(text).action=='clarification'

@pytest.mark.parametrize('text',['0.5 kg rice','2 kg rice, 1 l oil','2 kg rice.','2 kg rice ₹200.50'])
def test_unambiguous_numeric_notation_still_supported(text):
    assert parse(text).action=='shopping'

@pytest.mark.parametrize('value,language',[('rice 2 kg\noil 1 l','en'),('ಅಕ್ಕಿ 2 ಕೆಜಿ; ಎಣ್ಣೆ 1 ಲೀಟರ್','kn'),('चावल 2 किलो; तेल 1 लीटर','hi'),('బియ్యం 2 కిలో; నూనె 1 లీటర్','te')])
def test_product_first_list(value,language):
    result=parse(value,language)
    assert not result.clarification
    assert [(i.product,i.quantity,i.unit) for i in result.items]==[('rice',Decimal(2),'kg'),('oil',Decimal(1),'l')]

@pytest.mark.parametrize('value',['rice -2 kg','rice 1/2 kg','rice 1,000 g','rice .5 kg'])
def test_product_first_ambiguous(value):
    assert parse(value).action=='clarification'
