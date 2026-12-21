"""Local ranking dashboard; no simulation or file IO in the renderer."""
from smash_demo.client.app.ranking import PAGE_SIZE
from smash_demo.client.presentation.theme import SKILL_COLORS

BG=(12,18,29)
PANEL=(22,32,48)
EDGE=(45,62,81)
TEXT=(232,240,250)
MUTED=(150,171,194)
CYAN=(75,221,226)
GOLD=(255,201,104)
GREEN=(111,218,155)
RED=(251,117,132)


def draw_ranking(pg,screen,geom,app,assets,_controllers):
  session=app.ranking
  jp=assets.use_jp
  tr=lambda j,e:j if jp else e
  s,m,l=assets.font_s,assets.font_m,assets.font_l
  screen.fill(BG)

  def text(value,x,y,color=TEXT,font=s,width=None,align="left"):
    img=font.render(str(value),True,color)
    if width and img.get_width()>width:
      img=pg.transform.smoothscale(img,(width,max(1,round(img.get_height()*width/img.get_width()))))
    rect=img.get_rect()
    if align=="center":
      rect.center=(x,y)
    elif align=="right":
      rect.midright=(x,y)
    else:
      rect.midleft=(x,y)
    screen.blit(img,rect)
  def rect(box,color=PANEL,outline=None,radius=8):
    pg.draw.rect(screen,color,box,border_radius=radius)
    if outline:
      pg.draw.rect(screen,outline,box,1,border_radius=radius)
  def line(x1,y1,x2,y2,color=EDGE):
    pg.draw.line(screen,color,(x1,y1),(x2,y2))
  def button(box,label,enabled=True,selected=False,focused=False,accent=CYAN):
    x,y,w,h=box
    rect(box,(27,58,70) if selected else (32,43,60) if enabled else (21,29,40),
         accent if enabled and (selected or focused) else EDGE)
    if focused and enabled:
      pg.draw.rect(screen,accent,box,2,border_radius=8)
    text(label,x+w//2,y+h//2,accent if selected else TEXT if enabled else (91,108,128),
         s,width=w-10,align="center")

  text("RANKING",32,39,CYAN,l)
  text("ANALYTICS",32,78,TEXT,m)
  text(tr("ぼけなす / Lv5    •    ローカル計測のみ","Bokenasu / Lv5    •    Local CPU only"),320,55,MUTED,m)
  progress=session.status
  done,total=progress.get("done",0),progress.get("total",0)
  state=progress.get("state","")
  status_names={"running":tr("計算中","Calculating"),"stopping":tr("中断処理中","Stopping"),
                "paused":tr("中断済み・再開可能","Paused / resumable"),"complete":tr("計算完了","Completed"),
                "error":tr("エラー","Error")}
  if progress:
    status=status_names.get(state,state)
    elapsed=progress.get("elapsed",0)
    eta=elapsed*(total-done)/done if done and session.busy else None
    suffix=f"   /   ETA ~{int(eta)}s" if eta is not None else ""
    text(f"{status}    {done:,} / {total:,}    {int(elapsed)}s{suffix}",32,105,
         RED if state=="error" else CYAN,m,width=945)
    rect((32,127,1136,7),(30,43,60),radius=3)
    if total:
      rect((32,127,round(1136*min(1,done/total)),7),CYAN,radius=3)
  else:
    text(tr("精密: 1,512試合   /   速報: 189試合（精密の選抜・対戦カードを使用）",
            "Precise: 1,512 matches / Quick: 189 matches from saved precise fixtures"),32,110,MUTED,s)
  data=session.summary
  meta=data["meta"] if data else {}
  labels={
    "precise":tr("精密計測  ▶","PRECISE  ▶"),
    "quick":tr("速報計測  ▶","QUICK  ▶"),
    "pause":tr("中断" if session.busy else "再開","Pause" if session.busy else "Resume"),
    "view_precise":tr("精密結果","Precise data"),"view_quick":tr("速報結果","Quick data"),
    "tab_finals":tr("総合ランキング","Final ranking"),
    "tab_qualifiers":tr("全252編成","All qualifiers"),
    "tab_roles":tr("キャラ分析","Character stats"),
    "tab_matchup":tr("相性マトリクス","Matchup matrix"),
    "tab_matches":tr("全試合ログ","Match log"),
    "tab_history":tr("計測履歴","History"),
    "phase":tr("予選データに切替" if session.role_phase=="final" else "本戦データに切替",
               "View qualifiers" if session.role_phase=="final" else "View finals"),
    "prev":"◀","next":"▶","back":tr("戻る  ESC","Back  ESC")}
  controls=session.controls()
  for i,(action,box,enabled) in enumerate(controls):
    if action.startswith("history:"):
      continue
    selected=(action=="tab_"+session.tab or
              action=="view_precise" and meta.get("mode")=="precise" or
              action=="view_quick" and meta.get("mode")=="quick")
    button(box,labels[action],enabled,selected,i==session.focus,
           GOLD if action=="precise" else CYAN)
  if data:
    mode=tr("精密","PRECISE") if meta["mode"]=="precise" else tr("速報","QUICK")
    text(f"{mode}   {meta['date'][:16].replace('T',' ')}",356,171,TEXT,m,width=430)
    fp=meta.get("fingerprint","")
    stale=fp!=session.code
    stamp=tr("ルール更新前の結果","Older game rules") if stale else tr("現在のルール","Current rules")
    text(stamp,356,191,GOLD if stale else MUTED,s)
    if meta.get("baseline"):
      text(tr("基準: ","Baseline: ")+meta["baseline"][:15],750,175,MUTED,s,width=416)
      text(tr("同一カード6戦の勝率差","Delta: same six fixtures"),750,191,MUTED,s,width=416)
    else:
      text(f"{data['metrics']['games']:,} matches   /   {meta.get('elapsed',0):.0f}s",750,175,MUTED,m)
  else:
    text(tr("まず精密計測を実行してください。","Run a precise calculation first."),356,179,MUTED,m)
  line(32,206,1168,206)

  def headers(columns,y=300):
    for label,x in columns:
      text(label,x,y,MUTED,s)
    line(32,y+13,1168,y+13)

  teams=data["teams"] if data else []
  def team_text(tid):
    return " / ".join(teams[tid])
  def skill(name,x,y,width=160):
    color=SKILL_COLORS.get(name,CYAN)
    pg.draw.circle(screen,color,(x+6,y),4)
    text(name,x+17,y,TEXT,s,width=width-17)
  def table_row(y,i):
    rect((32,y-12,1136,24),(25,36,53) if i%2==0 else (19,28,41),radius=3)
  def rate_bar(rate,x,y,width=100):
    rect((x,y-4,width,8),(40,53,69),radius=3)
    if rate:
      rect((x,y-4,round(width*min(100,rate)/100),8),GREEN if rate>=50 else GOLD,radius=3)

  tab=session.tab
  if tab=="history":
    headers([(tr("計測日時","Date"),45), (tr("モード","Mode"),270),
             (tr("進捗","Matches"),427),(tr("状態","Status"),600),
             (tr("時間","Time"),820),(tr("基準精密","Baseline"),936)])
    for i,row in enumerate(session.rows()[session.page*PAGE_SIZE:(session.page+1)*PAGE_SIZE]):
      y=329+i*26
      table_row(y,i)
      focused=any(j==session.focus and a=="history:"+row["id"] for j,(a,_,_) in enumerate(controls))
      if focused:
        pg.draw.rect(screen,CYAN,(32,y-12,1136,24),1,border_radius=3)
      text(row["date"][:19].replace("T"," "),45,y)
      text(row["mode"].upper(),270,y,CYAN if row["mode"]=="quick" else GOLD)
      text(f"{row['done']}/{row['total']}",427,y)
      text(status_names.get(row["state"],row["state"]),600,y,GREEN if row["complete"] else MUTED,width=205)
      text(f"{row['elapsed']:.0f}s",820,y)
      text((row["baseline"] or "—")[:15],936,y,MUTED)
    if not session.history:
      text(tr("まだ計測履歴がありません。","No calculation history yet."),600,420,MUTED,m,align="center")
  elif not data:
    rect((32,274,1136,354),PANEL,EDGE)
    text(tr("データがありません","NO RANKING DATA"),600,375,CYAN,l,align="center")
    text(tr("右上の精密計測で全252編成を比較します。","Start a precise run to evaluate all 252 teams."),
         600,438,TEXT,m,align="center")
    text(tr("完了後に速報計測が解放されます。結果はPC内に自動保存されます。",
            "Quick mode unlocks after a precise run. All results are saved locally."),600,477,MUTED,s,align="center")
  elif tab in ("finals","qualifiers"):
    rows=session.rows()
    if tab=="qualifiers" and not rows:
      text(tr("速報には予選がありません。精密結果を表示してください。",
              "Quick runs have no qualifiers. Open precise data."),600,421,MUTED,m,align="center")
    else:
      if tab=="finals":
        best=rows[0]
        metrics=data["metrics"]
        text(tr("最高勝率  ","Top win rate  ")+f"{best['rate']:.1f}%",32,281,GREEN,m)
        text(tr("全試合  ","Games  ")+f"{metrics['games']:,}",310,281,TEXT,m)
        text(tr("平均試合  ","Avg match  ")+f"{metrics['avg_seconds']:.1f}s",548,281,TEXT,m)
        text(tr("左勝率  ","Left win  ")+f"{100*metrics['left_wins']/max(1,metrics['games']):.1f}%",851,281,MUTED,m)
      else:
        text(tr("各メイン28編成 / 上位7編成が本戦通過",
                "28 teams per main / Top seven advance"),32,281,TEXT,m)
      headers([(tr("順位","Rank"),45),(tr("メイン","Main"),112),(tr("サブ1","Sub 1"),278),
               (tr("サブ2","Sub 2"),445),(tr("勝-敗-分","W-L-D"),611),(tr("勝率","Rate"),705),
               (tr("HP差","HP diff"),891),(tr("秒","Sec"),996),
               (tr("通過","Final") if tab=="qualifiers" else tr("同条件差","vs same") if meta["mode"]=="quick" else tr("試合","Games"),1070)])
      for i,row in enumerate(rows[session.page*PAGE_SIZE:(session.page+1)*PAGE_SIZE]):
        y=329+i*26
        table_row(y,i)
        rank=row["group_position"] if tab=="qualifiers" else row["rank"]
        text(f"{rank:02}",45,y,GOLD if rank<=3 else MUTED,m)
        for x,name in zip((112,278,445),teams[row["team"]]):
          skill(name,x,y,164)
        text(f"{row['wins']}-{row['losses']}-{row['draws']}",611,y)
        text(f"{row['rate']:.1f}%",705,y,GREEN if row["rate"]>=50 else TEXT)
        rate_bar(row["rate"],775,y,97)
        diff=row["hp_diff"]*100
        text(f"{diff:+.1f}%",891,y,GREEN if diff>=0 else RED)
        text(f"{row['seconds']:.0f}",996,y)
        if tab=="qualifiers":
          text(("PASS "+str(row["final_rank"]) if row["selected"] else "—"),1070,y,
               GREEN if row["selected"] else MUTED,width=90)
        elif meta["mode"]=="quick":
          prior=meta.get("baseline_rates",{}).get(str(row["team"]))
          change=row["rate"]-prior if prior is not None else None
          text(f"{change:+.1f}pt" if change is not None else "—",1070,y,
               GREEN if change is not None and change>=0 else RED if change is not None else MUTED,width=90)
        else:
          text(row["games"],1070,y,MUTED)
  elif tab=="roles":
    key="qualifier_roles" if session.role_phase=="qualifier" else "roles"
    text(tr("重複キャラ同士の対戦は除外 / 勝率順","Shared characters excluded / sorted by win rate"),
         32,285,MUTED,s,width=850)
    for n,role in enumerate(("main","sub")):
      x=32+n*574
      rect((x,315,560,310),PANEL,EDGE)
      text(tr("メイン","MAIN") if role=="main" else tr("サブ","SUB"),x+18,334,CYAN,m)
      text("W-L-D",x+241,334,MUTED)
      text(tr("勝率","WR"),x+340,334,MUTED)
      text(tr("HP差","HP"),x+485,334,MUTED)
      for i,row in enumerate(data[key][role]):
        y=363+i*28
        text(f"{i+1:02}",x+15,y,GOLD if i==0 else MUTED)
        skill(row["character"],x+53,y,175)
        text(f"{row['wins']}-{row['losses']}-{row['draws']}",x+241,y,width=93)
        text(f"{row['rate']:.1f}%",x+340,y,GREEN if row["rate"]>=50 else TEXT)
        rate_bar(row["rate"],x+407,y,63)
        text(f"{row['hp_diff']*100:+.1f}",x+486,y,GREEN if row["hp_diff"]>=0 else RED)
  elif tab=="matchup":
    key="qualifier_matchup" if session.role_phase=="qualifier" else "matchup"
    matrix=data[key]
    names=list(matrix)
    text(tr("行のメインが列のメインに勝った割合 / — は未対戦",
            "Row main win rate versus column main / — means no matchup"),32,286,MUTED,s,width=870)
    x0,y0,cw,ch=187,333,108,29
    for i,a in enumerate(names):
      text(a,x0+i*cw+cw//2,y0-13,SKILL_COLORS.get(a,TEXT),s,width=cw-4,align="center")
      text(a,43,y0+i*ch+ch//2,SKILL_COLORS.get(a,TEXT),s,width=135)
      for j,b in enumerate(names):
        v=matrix[a].get(b)
        rate=v["rate"] if v else None
        color=(39,61+int(rate*.8),63+int(rate*.4)) if rate is not None and rate>=50 else (
            (64+int((50-rate)*1.4),40,54) if rate is not None else (24,33,46))
        box=(x0+j*cw,y0+i*ch,cw-3,ch-3)
        rect(box,color,radius=3)
        text(f"{rate:.0f}%" if rate is not None else "—",box[0]+(cw-3)//2,box[1]+(ch-3)//2,
             TEXT if v else MUTED,s,align="center")
  elif tab=="matches":
    headers([(tr("段階","Phase"),40),(tr("左編成","Left team"),120),
             (tr("右編成","Right team"),480),(tr("勝者","Winner"),840),
             (tr("残HP","HP left/right"),920),("sec",1082)])
    for i,row in enumerate(session.rows()[session.page*PAGE_SIZE:(session.page+1)*PAGE_SIZE]):
      y=329+i*26
      table_row(y,i)
      text("Q" if row["phase"]=="qualifier" else "F",45,y,MUTED)
      text(team_text(row["left"]),120,y,width=350)
      text(team_text(row["right"]),480,y,width=350)
      text({1:"L",2:"R",None:"DRAW"}[row["winner"]],840,y,CYAN)
      text(f"{row['hp1']*100:.0f} / {row['hp2']*100:.0f}%",920,y)
      text(f"{row['seconds']:.0f}",1082,y,MUTED)

  if session.error:
    text(session.error,32,641,RED,s,width=1136)
  elif not session.precise:
    text(tr("速報は精密計測の完了後に利用できます。","Quick unlocks after the first precise run."),32,641,GOLD)
  else:
    text(tr("矢印: ボタン選択・ページ移動   Enter: 決定   Esc: 戻る",
            "Arrows: select / page   Enter: confirm   Esc: back"),32,641,MUTED)
  text(str(session.root),32,681,MUTED,s,width=755)
  text(f"{session.page+1} / {session.pages}",802,681,TEXT,s,align="right")
