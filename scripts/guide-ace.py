from pathlib import Path
import sys,os,shutil
root=Path('D:/ace-music-skill')
sys.path.insert(0,str(root))
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams,GenerationConfig,generate_music
h=AceStepHandler()
print(h.initialize_service(project_root=str(root),config_path='acestep-v15-turbo',device='cuda',use_flash_attention=False,compile_model=False,offload_to_cpu=True,offload_dit_to_cpu=True))
out=Path('logs/ace')
out.mkdir(exist_ok=True)
for name,seed,caption in [
 ('Snowfall',241225,'Magical Christmas orchestral film score, sparkling instantly memorable celesta music box hook answered by playful pizzicato strings, festive sleigh bells, glockenspiel, sweeping high violins and warm french horns soar into a joyous wondrous cinematic crescendo, rhythmic ticking clockwork percussion, whimsical flying through snow, lush stereo instrumental soundtrack, clean studio recording'),
 ('Stardust',813654,'Uplifting Christmas symphonic electronic pop instrumental, catchy sparkling bell melody from the first beat, sleigh bells, driving punchy drums and bouncy staccato strings, magical orchestral build into euphoric melodic future bass drop with wide shimmering synths, warm bass, soaring strings, exciting winter fantasy game trailer music, polished stereo production')]:
 p=GenerationParams(caption=caption,lyrics='[Instrumental]',instrumental=True,bpm=120,keyscale='D major',timesignature='4',duration=36,inference_steps=8,seed=seed,thinking=False,use_cot_metas=False,use_cot_caption=False,use_cot_language=False)
 c=GenerationConfig(batch_size=1,use_random_seed=False,seeds=[seed],audio_format='wav')
 r=generate_music(h,LLMHandler(),p,c,save_dir=str(out.absolute()))
 if not r.success:raise RuntimeError(str(r.error))
 shutil.copyfile(r.audios[0]['path'],out/(name+'.wav'))
 print(name,'ready')
