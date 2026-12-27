"""Lesson-specific magnified crops of the actual match renderer."""
from dataclasses import dataclass
import math

from smash_demo.client.app.tutorial import LESSONS
from smash_demo.client.app.tutorial_demo import build_demo
from smash_demo.client.presentation.field_renderer import draw_field
from smash_demo.client.presentation.hud_renderer import draw_damage_popups, draw_hud
from smash_demo.client.presentation.theme import (
    WHITE, YELLOW, single_hud_panel_bounds, single_skill_card_bounds,
)


@dataclass(frozen=True)
class Crop:
  title: tuple
  bounds: tuple
  before: bool = False
  card: bool = False


def _value(value, unit=""):
  number = str(round(value)) if abs(value-round(value)) < .045 else f"{value:.1f}"
  return f"{number} {unit}".strip()


def _window(g, points, min_width=320, min_height=160):
  """Enclose focus points in the field area, including a castle's edge."""
  x0 = min(x for x,y in points)
  x1 = max(x for x,y in points)
  y0 = min(y for x,y in points)
  y1 = max(y for x,y in points)
  width = min(g.width,max(min_width,math.ceil(x1-x0)))
  height = min(g.field_height,max(min_height,math.ceil(y1-y0)))
  x = max(0,min(g.width-width,round((x0+x1-width)/2)))
  y = max(g.field_top,min(g.field_bottom-height,round((y0+y1-height)/2)))
  return x,y,width,height


def _around(points, x, y, rx, ry=None):
  ry = rx if ry is None else ry
  points.extend(((x-rx,y-ry),(x+rx,y+ry)))


def _field_crops(demo,kind,character,variant):
  frames=demo.frames
  g=frames[0].scene.geometry
  pops=[p for f in frames for p in f.scene.ball.damage_popups]
  if character=="Poisoner":
    # A separate view of the impact and of the delayed poison number:
    # they occur at different vertical positions, so never shrink both
    # into a tiny inset. The second crop is also shown when no tick occurs.
    x=next((p[0] for p in pops),g.field_right-80)
    return (
        Crop(("城への着弾","Castle impact"),_window(g,[(x-100,g.field_top),(g.field_right+12,g.field_top+185)],240,185)),
        Crop(("時間差の毒ダメージ","Delayed poison damage"),_window(g,[(x-105,g.center_y_int-100),(g.field_right+12,g.center_y_int+95)],240,200)),
    )
  if pops:
    # Pick the same world coordinates for both panels, even when the left
    # example has not incurred damage. Leave room for the animated glyph.
    points=[]
    for x,y,_,_ in pops:
      wall=g.field_left if x<g.center_x else g.field_right
      _around(points,x,y-10,95,85)
      _around(points,wall,y,18,32)
    title=("爆発・着弾の拡大","Blast / impact close-up") if character=="Booom" else ("着弾とダメージ表示","Impact / damage popup")
    return (Crop(title,_window(g,points,390,190)),)
  points=[]
  target_enemy=character in ("Power","Booom")
  ball_related=kind in ("hit","stamina","break","sp") or character in ("Power","Booom") or character in ("Giant","Haste") and kind=="main"
  for frame in frames:
    s=frame.scene
    p=s.p2 if target_enemy else s.p1
    _around(points,p.x,p.y,p.radius+24)
    if ball_related:
      _around(points,s.ball.x,s.ball.y,s.ball.radius+12)
    if frame.arrow:
      for x,y in frame.arrow:
        _around(points,x,y,12)
    if s.ball.booom_blast:
      x,y,radius,_=s.ball.booom_blast
      _around(points,x,y,radius+5)
  if character=="Giant" and kind=="main":
    title=("オーラと球の接触範囲","Aura and contact range")
  elif character in ("Speed","Haste") or kind=="move":
    title=("移動位置・軌道の拡大","Movement and path close-up")
  elif character=="Booom":
    title=("爆発・返球の拡大","Explosion / return close-up")
  elif ball_related:
    title=("球が接触する位置","Ball contact close-up")
  else:
    title=("スキル効果の拡大","Skill effect close-up")
  return (Crop(title,_window(g,points)),)


def _gauge(g,side,rows,title,before=False):
  # The same HUD pixels as a normal match. Cut to the relevant rows rather
  # than redrawing a lookalike or scaling the entire player HUD.
  x,_,w,_=single_hud_panel_bounds(g,side)
  top, bottom = {"hp":(14,43),"st":(43,70),"status":(66,94),"st_status":(43,94),
                 "hp_st":(14,70),"all":(14,94)}[rows]
  return Crop(title,(x+8,top,w-16,bottom-top),before)


def _card(g,slot,title,*,alcohol=False,two=False):
  x,y,w,h=single_skill_card_bounds(g,slot)
  if alcohol:
    return Crop(title,(x-2,y-37,w+4,42),card=True)
  if two:
    x2,_,w2,_=single_skill_card_bounds(g,slot+1)
    w=x2+w2-x
  return Crop(title,(x-2,y-2,w+4,h+4),card=True)


OWN_HP=("自分のHP・攻撃力","Your HP / ATK")
ENEMY_HP=("相手のHP","Enemy HP")
OWN_ST=("自分のST","Your ST")
ENEMY_ST=("相手のST","Enemy ST")
OWN_SP=("自分のSP","Your SP")
OWN_STATS=("自分のST・SP・移動速度","Your ST / SP / speed")
SKILL=("スキルの状態","Skill state")


def _detail_crops(g,kind,character,variant):
  def own(rows,title,before=False): return _gauge(g,1,rows,title,before)
  def enemy(rows,title): return _gauge(g,2,rows,title)
  def skill(): return _card(g,2 if kind=="main" else 0,SKILL)
  if character is None:
    if kind=="move": return ()
    if kind in ("hit","stamina","break","sp"): return (own("st_status",OWN_STATS),)
    if kind in ("defend","lose"): return (own("hp",OWN_HP),)
    if kind in ("goal","match"): return (enemy("hp",ENEMY_HP),)
    if kind=="smash": return (enemy("hp",ENEMY_HP),own("status",OWN_SP))
    if kind=="subs": return (own("hp",OWN_HP),_card(g,0,("サブ1・2の待ち時間","Sub 1 / 2 cooldown"),two=True))
  if character=="Power":
    return (enemy("st",ENEMY_ST) if kind=="main" and not variant else enemy("hp",ENEMY_HP),
            own("hp",OWN_HP))
  if character=="Rainbless":
    if kind=="sub":
      return (own("hp",("着弾前のHP・シールド","HP / shield before impact"),True),
              own("hp",("着弾後のHP","HP after impact")))
    return (own("hp",OWN_HP),skill())
  if character=="Speed":
    return (own("st_status",OWN_STATS),skill())
  if character=="Giant":
    return (own("st",OWN_ST),skill())
  if character=="Haste":
    return (enemy("hp",ENEMY_HP),skill()) if kind=="sub" else (skill(),)
  if character=="Booom":
    return (enemy("hp",ENEMY_HP) if kind=="main" and variant else enemy("st",ENEMY_ST),skill())
  if character=="Drinker":
    if kind=="main":
      return (own("hp_st",("自分のHP・ST","Your HP / ST")),
              _card(g,2,("酔いゲージ・酒","Alcohol gauge / bottles"),alcohol=True))
    return (own("hp_st",("自分のHP・ST","Your HP / ST")),skill())
  if character=="Shrine Maiden":
    return (own("hp",OWN_HP),skill())
  if character=="Grim Reaper":
    if kind=="sub":
      return (own("hp",OWN_HP),enemy("hp",ENEMY_HP))
    return (own("status",("ブラッドレベル","Blood level")),enemy("hp",ENEMY_HP) if variant else own("hp",OWN_HP))
  if character=="Poisoner":
    return (enemy("hp",ENEMY_HP),own("status",("毒の状態・SP","Poison status / SP"))) if kind=="main" else (enemy("hp",ENEMY_HP),skill())
  raise ValueError((kind,character,variant))


def _raw_capture(pg,frame,assets,controllers,*,before=False):
  scene=frame.before_impact if before else frame.scene
  g=scene.geometry
  image=pg.Surface((g.width,g.height))
  draw_field(pg,image,g,scene,assets)
  draw_hud(pg,image,g,scene,assets,controllers)
  # Match the normal game's render pipeline. Damage numbers are a separate
  # pass and are NOT part of draw_field or draw_hud.
  draw_damage_popups(
      image,scene.ball,assets.font_l,g,pygame_mod=pg,
      wind_popups=getattr(getattr(scene,"_wind_spin_tracker",None),"popup_flags",()),
      haste_popups=getattr(getattr(scene,"_haste_visual_tracker",None),"popup_flags",()),
      skill_popups=getattr(getattr(scene,"_damage_skill_tracker",None),"popup_styles",()),
  )
  if not before and frame.arrow:
    start,end=frame.arrow
    if math.dist(start,end)>10:
      dx,dy=end[0]-start[0],end[1]-start[1]
      length=math.hypot(dx,dy)
      ux,uy=dx/length,dy/length
      pg.draw.line(image,YELLOW,start,end,5)
      pg.draw.circle(image,YELLOW,(round(start[0]),round(start[1])),8,3)
      pg.draw.polygon(image,YELLOW,(end,(end[0]-ux*20-uy*8,end[1]-uy*20+ux*8),
                                  (end[0]-ux*20+uy*8,end[1]-uy*20-ux*8)))
  return image


def _fit(pg, raw, crop, destination):
  """Uniform aspect ratio: a radius or gauge must not be distorted."""
  source=raw.subsurface(pg.Rect(crop.bounds))
  factor=min(destination.width/source.get_width(),destination.height/source.get_height())
  width=max(1,round(source.get_width()*factor))
  height=max(1,round(source.get_height()*factor))
  image=pg.transform.smoothscale(source,(width,height))
  return image,image.get_rect(center=destination.center)


def _tile(pg,canvas,raw,crop,rect,assets,color,lang,*,inline_width=0):
  label=assets.font_s.render(crop.title[lang],True,(202,218,234))
  if inline_width:
    text_width=inline_width
    canvas.blit(label,(rect.x+3,rect.centery-label.get_height()//2))
    dest=pg.Rect(rect.x+text_width,rect.y+2,rect.width-text_width,rect.height-4)
  else:
    canvas.blit(label,label.get_rect(centerx=rect.centerx,top=rect.y))
    dest=pg.Rect(rect.x+1,rect.y+21,rect.width-2,rect.height-22)
  image,placed=_fit(pg,raw,crop,dest)
  canvas.blit(image,placed)
  pg.draw.rect(canvas,color,placed.inflate(2,2),1,border_radius=2)


def _capture(pg,frame,field,details,assets,controllers,size,color,lang):
  canvas=pg.Surface(size)
  canvas.fill((23,36,53))
  raw=_raw_capture(pg,frame,assets,controllers)
  before=_raw_capture(pg,frame,assets,controllers,before=True) if any(d.before for d in details) else None
  w,h=size
  field_h=235 if details else h
  columns=len(field)
  for i,crop in enumerate(field):
    x=i*(w+8)//columns
    tile_w=(w-8*(columns-1))//columns
    _tile(pg,canvas,raw,crop,pg.Rect(x,0,tile_w,field_h),assets,color,lang)
  if not details:
    return canvas
  y=field_h+7
  dh=h-y
  if len(details)==2 and not any(d.card for d in details):
    # The actual gauge rows are stacked at nearly twice their native size.
    label_width=max(134,*(assets.font_s.size(crop.title[lang])[0]+10 for crop in details))
    for i,crop in enumerate(details):
      _tile(pg,canvas,before if crop.before else raw,crop,pg.Rect(0,y+i*(dh//2),w,dh//2),assets,color,lang,inline_width=label_width)
  elif len(details)==2:
    # Gauge and ability / resource card have different aspect ratios.
    # Give the gauge most of the width; preserve both proportions.
    right_w=180 if details[1].bounds[2]<150 else 218
    _tile(pg,canvas,raw,details[0],pg.Rect(0,y,w-right_w-8,dh),assets,color,lang)
    _tile(pg,canvas,raw,details[1],pg.Rect(w-right_w,y,right_w,dh),assets,color,lang)
  else:
    _tile(pg,canvas,raw,details[0],pg.Rect(0,y,w,dh),assets,color,lang)
  return canvas


def draw_demo(pg, screen, geom, app, assets, controllers, title, action, concept,
              hint, prompt, step, total, color, *, text_block):
  """Cache close-ups of generated real-rule scenes; never advance live play."""
  t=app.tutorial
  jp=assets.use_jp
  lang=0 if jp else 1
  if t.demo is None:
    t.demo=build_demo(app,assets,pg)
  demo=t.demo
  kind,character=LESSONS[t.index]
  colors=((149,177,203),color)
  gap=20
  margin=30
  col=(geom.width-2*margin-gap)//2
  image_w=col-16
  image_h=358
  size=(image_w,image_h)
  cache_key=(lang,size,controllers.assignments[0],t.index,t.variant)
  if t.demo_render is None or t.demo_render[0]!=cache_key:
    field=_field_crops(demo,kind,character,t.variant)
    details=_detail_crops(geom,kind,character,t.variant)
    t.demo_render=(cache_key,tuple(_capture(pg,f,field,details,assets,controllers,size,c,lang)
                                   for f,c in zip(demo.frames,colors)))
  screen.fill((12,21,34))
  text_block(screen,assets.font_m,f"{step}/{total}   {title}",margin,15,geom.width-2*margin,color,jp)
  text_block(screen,assets.font_s,concept,margin,46,geom.width-2*margin,WHITE,jp)
  text_block(screen,assets.font_s,demo.caption[lang],margin,77,geom.width-2*margin,(174,196,219),jp)
  header_y=104
  image_y=137
  metrics_y=image_y+image_h+5
  for i,(frame,tint,image) in enumerate(zip(demo.frames,colors,t.demo_render[1])):
    x=margin+i*(col+gap)
    rect=pg.Rect(x,header_y,col,metrics_y+3*24+5-header_y)
    pg.draw.rect(screen,(23,36,53),rect,border_radius=9)
    pg.draw.rect(screen,tint,rect,1,border_radius=9)
    label=assets.font_m.render(demo.labels[i][lang],True,tint)
    screen.blit(label,label.get_rect(centerx=rect.centerx,top=header_y+4))
    screen.blit(image,(x+8,image_y))
    for j,metric in enumerate(frame.metrics):
      y=metrics_y+j*24
      name=assets.font_s.render(metric.name[lang],True,WHITE)
      screen.blit(name,(x+12,y))
      value=_value(metric.value,metric.unit)
      other=demo.frames[0].metrics[j]
      difference=metric.value-other.value
      if i and abs(difference)>.045:
        value+=f"  ({'+' if difference>0 else ''}{_value(difference)})"
      rendered=assets.font_s.render(value,True,tint if i else WHITE)
      screen.blit(rendered,rendered.get_rect(right=x+col-12,top=y))
  footer_y=metrics_y+3*24+12
  text_block(screen,assets.font_m,action,margin,footer_y,geom.width-2*margin,YELLOW,jp)
  text_block(screen,assets.font_s,hint,margin,footer_y+31,geom.width-2*margin,(190,208,225),jp)
  pg.draw.line(screen,(58,80,107),(margin,geom.height-42),(geom.width-margin,geom.height-42))
  text_block(screen,assets.font_s,prompt,margin,geom.height-32,geom.width-2*margin,YELLOW,jp)


def draw_teaching_page(pg, screen, geom, app, assets, controllers, page_id,
                       title, step, total, page_no, page_total, color, prompt, keys, *, text_block):
  """Enlarged, labelled gameplay photographs in the order the cues appear."""
  from smash_demo.client.app.tutorial_demo import build_teaching_page
  t=app.tutorial
  jp=assets.use_jp
  lang=0 if jp else 1
  key=(page_id,lang,controllers.assignments[0],tuple(keys))
  if t.teaching_render is None or t.teaching_render[0]!=key:
    page=build_teaching_page(app,assets,pg,page_id)
    raws=tuple(_raw_capture(pg,f,assets,controllers) for f in page.frames)
    if page.layout=="slash_field":
      # Teach the same visual cue that the player will see in practice.
      from smash_demo.client.presentation.ui.tutorial import draw_haste_timing_zone
      draw_haste_timing_zone(pg,raws[0],assets,page.frames[0].scene.p1.haste_rift)
    t.teaching_render=(key,page,raws)
  _,page,raws=t.teaching_render
  layout=page.layout
  def tr(pair):
    return pair[lang].format(sub1=keys[0],sub2=keys[1],main=keys[2],smash=keys[3])
  def card(slot, label=("カードの拡大","Skill card")):
    return _card(geom,slot,label)
  def field(points,label,min_width=260,min_height=180):
    return Crop(label,_window(geom,points,min_width,min_height))
  crops=[]
  if layout in ("rift_card","dash_field","bomb_card"):
    points=[]
    for f in page.frames:
      s=f.scene
      p,b=s.p1,s.ball
      if layout!="bomb_card":
        _around(points,p.x,p.y,p.radius+25)
      if layout in ("dash_field","bomb_card"):
        _around(points,b.x,b.y,b.radius+22)
      if p.haste_rift:
        _around(points,*p.haste_rift,45)
      if p.haste_slash:
        _around(points,p.haste_slash[0],p.haste_slash[1],55,114)
      if f.arrow:
        for x,y in f.arrow:
          _around(points,x,y,8)
    field_title={"rift_card":("裂け目と自機","Rift & player"),
                 "dash_field":("移動の方向","Direction of movement"),
                 "bomb_card":("爆弾付きの球","Bomb on ball")}[layout]
    crops.append(field(points,field_title,230 if layout=="bomb_card" else 300,165 if layout=="bomb_card" else 180))
  if layout in ("rift_card","bomb_card","main_card"):
    crops.append(card(2))
  elif layout=="smash_card":
    crops.extend((card(3,("スマッシュカード","Smash card")),_gauge(geom,1,"status",("SPの表示","SP status"))))
  elif layout=="sub_cards":
    crops.extend((_card(geom,0,("サブ1・2のカード","Sub 1 and 2"),two=True),_gauge(geom,1,"hp",("HPの表示","HP"))))
  elif layout=="dash_field":
    crops.append(_gauge(geom,1,"st",("STの表示","ST")))
  elif layout=="alcohol_card":
    crops.extend((_card(geom,2,("酒瓶・酔いゲージ","Bottles / alcohol"),alcohol=True),card(2)))
  elif layout in ("status_card","sub_status"):
    crops.extend((card(0 if layout=="sub_status" else 2),_gauge(geom,1,"status",("自分の状態","Your status"))))
  screen.fill((12,21,34))
  margin,gap=30,18
  jp_page=f"説明 {page_no}/{page_total}" if jp else f"Guide {page_no}/{page_total}"
  text_block(screen,assets.font_m,f"{step}/{total}   {title}   |   {jp_page}",margin,15,geom.width-2*margin,color,jp)
  text_block(screen,assets.font_m,tr(page.title),margin,50,geom.width-2*margin,WHITE,jp)
  text_block(screen,assets.font_s,tr(page.note),margin,84,geom.width-2*margin,(190,208,225),jp)
  n=len(page.frames)
  col=(geom.width-2*margin-gap*(n-1))//n
  for i,(f,raw) in enumerate(zip(page.frames,raws)):
    x=margin+i*(col+gap)
    box=pg.Rect(x,122,col,526)
    pg.draw.rect(screen,(23,36,53),box,border_radius=10)
    pg.draw.rect(screen,color if i==n-1 and layout!="main_card" else (89,111,138),box,1,border_radius=10)
    heading=assets.font_m.render(tr(f.title),True,color if i==n-1 and layout!="main_card" else WHITE)
    screen.blit(heading,heading.get_rect(centerx=box.centerx,top=box.y+12))
    frame_crops=crops
    if layout=="slash_field":
      # The serve, contact, and damage occur far apart. Crop each real
      # photograph independently instead of shrinking them into one field.
      s=f.scene
      p,b=s.p1,s.ball
      points=[]
      if i<2:
        _around(points,p.x,p.y,p.radius+20)
        _around(points,b.x,b.y,b.radius+20)
        if p.haste_rift:
          _around(points,*p.haste_rift,40)
        if p.haste_slash:
          _around(points,p.haste_slash[0],p.haste_slash[1],60,105)
        label=("接近する球","Incoming ball") if i==0 else ("斬撃の命中","Slash contact")
      else:
        for px,py,_,_ in b.damage_popups:
          _around(points,px,py-10,90,85)
        _around(points,b.x,b.y,28)
        label=("着弾とダメージ","Impact and damage")
      frame_crops=[field(points,label,260,180),_gauge(geom,2,"hp",("敵HP","Enemy HP"))]
      heights=(235,118)
    elif len(crops)==1:
      heights=(315,)
    elif layout in ("rift_card","bomb_card","dash_field"):
      heights=(210,154)
    elif layout in ("smash_card","sub_cards","status_card","sub_status"):
      heights=(238,112)
    elif layout=="alcohol_card":
      heights=(125,215)
    else:
      heights=(175,175)
    y=box.y+46
    for crop,h in zip(frame_crops,heights):
      _tile(pg,screen,raw,crop,pg.Rect(x+11,y,col-22,h),assets,color,lang)
      y+=h+8
    text_block(screen,assets.font_m,tr(f.instruction),x+17,max(y+4,box.y+425),col-34,WHITE,jp)
    if i<n-1 and layout!="main_card":
      pg.draw.polygon(screen,(185,200,220),((box.right+5,380),(box.right+14,388),(box.right+5,396)))
  pg.draw.line(screen,(58,80,107),(margin,geom.height-42),(geom.width-margin,geom.height-42))
  text_block(screen,assets.font_s,prompt,margin,geom.height-32,geom.width-2*margin,YELLOW,jp)
