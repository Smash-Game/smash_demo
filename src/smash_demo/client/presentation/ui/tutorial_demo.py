"""Side-by-side game-state photographs with enlarged, measured gauges."""
import math

from smash_demo.client.app.tutorial_demo import build_demo
from smash_demo.client.presentation.field_renderer import draw_field
from smash_demo.client.presentation.hud_renderer import draw_hud
from smash_demo.client.presentation.theme import WHITE, YELLOW, single_hud_panel_bounds


def _value(value, unit=""):
  number = str(round(value)) if abs(value-round(value)) < .045 else f"{value:.1f}"
  return f"{number} {unit}".strip()


def _highlight(pg, image, scene, metrics, color):
  g = scene.geometry
  for metric in metrics:
    name = metric.name[1]
    for token, part in (("HP",0),("ST",1),("SP",2),("Shield",0)):
      if token not in name or name in ("ST recovery delay",):
        continue
      side = 2 if name.startswith("Enemy") else 1
      x,y,w,_ = single_hud_panel_bounds(g,side)
      offset,height = ((0,34),(32,25),(57,25))[part]
      pg.draw.rect(image,color,(x-3,y+offset,w+6,height),3,border_radius=4)
      break


def _capture(pg, frame, assets, controllers, size, color):
  scene = frame.scene
  g = scene.geometry
  image=pg.Surface((g.width,g.height))
  image.fill((9,17,27))
  draw_field(pg,image,g,scene,assets)
  draw_hud(pg,image,g,scene,assets,controllers)
  _highlight(pg,image,scene,frame.metrics,color)
  if frame.arrow:
    start,end=frame.arrow
    if math.dist(start,end)>10:
      dx,dy=end[0]-start[0],end[1]-start[1]
      length=math.hypot(dx,dy)
      ux,uy=dx/length,dy/length
      pg.draw.line(image,YELLOW,start,end,5)
      pg.draw.circle(image,YELLOW,(round(start[0]),round(start[1])),8,3)
      pg.draw.polygon(image,YELLOW,(end,(end[0]-ux*20-uy*8,end[1]-uy*20+ux*8),
                                  (end[0]-ux*20+uy*8,end[1]-uy*20-ux*8)))
  return pg.transform.smoothscale(image,size)


def draw_demo(pg, screen, geom, app, assets, controllers, title, action, concept,
              hint, prompt, step, total, color, *, text_block):
  """Cache real match screenshots; no simulation updates on render frames."""
  t=app.tutorial
  jp=assets.use_jp
  lang=0 if jp else 1
  if t.demo is None:
    t.demo=build_demo(app,assets,pg)
  demo=t.demo
  colors=((149,177,203),color)
  gap=20
  margin=30
  col=(geom.width-2*margin-gap)//2
  image_w=col-16
  image_h=round(image_w*geom.height/geom.width)
  size=(image_w,image_h)
  # Language/device changes require new screenshots, but do not resimulate.
  cache_key=(lang,size,controllers.assignments[0])
  if t.demo_render is None or t.demo_render[0]!=cache_key:
    t.demo_render=(cache_key,tuple(_capture(pg,f,assets,controllers,size,c)
                                   for f,c in zip(demo.frames,colors)))
  screen.fill((12,21,34))
  text_block(screen,assets.font_m,f"{step}/{total}   {title}",margin,15,geom.width-2*margin,color,jp)
  text_block(screen,assets.font_s,concept,margin,46,geom.width-2*margin,WHITE,jp)
  caption=demo.caption[lang]
  text_block(screen,assets.font_s,caption,margin,77,geom.width-2*margin,(174,196,219),jp)
  header_y=104
  image_y=137
  metrics_y=image_y+image_h+8
  for i,(frame,tint,image) in enumerate(zip(demo.frames,colors,t.demo_render[1])):
    x=margin+i*(col+gap)
    rect=pg.Rect(x,header_y,col,metrics_y+3*26+5-header_y)
    pg.draw.rect(screen,(23,36,53),rect,border_radius=9)
    pg.draw.rect(screen,tint,rect,1,border_radius=9)
    label=assets.font_m.render(demo.labels[i][lang],True,tint)
    screen.blit(label,label.get_rect(centerx=rect.centerx,top=header_y+4))
    screen.blit(image,(x+8,image_y))
    pg.draw.rect(screen,tint,(x+7,image_y-1,image_w+2,image_h+2),1)
    for j,metric in enumerate(frame.metrics):
      y=metrics_y+j*26
      name=assets.font_s.render(metric.name[lang],True,WHITE)
      screen.blit(name,(x+12,y))
      value=_value(metric.value,metric.unit)
      other=demo.frames[0].metrics[j]
      difference=metric.value-other.value
      if i and abs(difference)>.045:
        value+=f"  ({'+' if difference>0 else ''}{_value(difference)})"
      rendered=assets.font_s.render(value,True,tint if i else WHITE)
      screen.blit(rendered,rendered.get_rect(right=x+col-12,top=y))
      if metric.cap:
        start=x+max(175,name.get_width()+25)
        end=x+col-max(160,rendered.get_width()+22)
        if end>start:
          bar=pg.Rect(start,y+6,end-start,9)
          pg.draw.rect(screen,(51,65,83),bar,border_radius=4)
          fill=bar.copy()
          fill.width=round(bar.width*min(1,max(0,metric.value/metric.cap)))
          if fill.width:
            pg.draw.rect(screen,tint,fill,border_radius=4)
  footer_y=metrics_y+3*26+14
  text_block(screen,assets.font_m,action,margin,footer_y,geom.width-2*margin,YELLOW,jp)
  text_block(screen,assets.font_s,hint,margin,footer_y+31,geom.width-2*margin,(190,208,225),jp)
  pg.draw.line(screen,(58,80,107),(margin,geom.height-42),(geom.width-margin,geom.height-42))
  text_block(screen,assets.font_s,prompt,margin,geom.height-32,geom.width-2*margin,YELLOW,jp)
