"""Local ranking dashboard; no simulation or file IO in the renderer."""
from smash_demo.client.app.ranking import PAGE_SIZE, MATRIX_PAGE, CHARACTER_PAGE
from smash_demo.client.app.ranking_engine import TEAMS, MAINS, TOTALS, FINALISTS_PER_MAIN, QUICK_GAMES
from smash_demo.client.app.ranking_metrics import CAUSES, BINS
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
         RED if state=="error" else CYAN,m,width=705)
    rect((32,127,1136,7),(30,43,60),radius=3)
    if total:
      rect((32,127,round(1136*min(1,done/total)),7),CYAN,radius=3)
  else:
    text(tr(f"精密: {TOTALS['precise']*session.repeats:,}試合  /  速報: {TOTALS['quick']*session.quick_repeats:,}試合（精密の選抜・対戦カードを使用）",
            f"Precise: {TOTALS['precise']*session.repeats:,} / Quick: {TOTALS['quick']*session.quick_repeats:,} matches"),32,110,MUTED,s,width=716)
  warning=tr("⚠ 計算にはしばらく時間を要するおそれがあります（PC性能・編成数・計測量による）",
             "Calculation time depends on PC, roster and sample size.")
  if session.precise and session.quick_repeats<session.repeats:
    warning+=tr(f"  /  速報上限 ×{session.precise_repeats}",f"  /  quick limited to ×{session.precise_repeats}")
  text(warning,32,145,GOLD,s,width=1136)
  data=session.summary
  meta=data["meta"] if data else {}
  labels={
    "precise":tr(f"精密 ×{session.repeats}  {TOTALS['precise']*session.repeats:,}戦",f"Precise ×{session.repeats}  {TOTALS['precise']*session.repeats:,}"),
    "quick":tr(f"速報 ×{session.quick_repeats}  {TOTALS['quick']*session.quick_repeats:,}戦",f"Quick ×{session.quick_repeats}  {TOTALS['quick']*session.quick_repeats:,}"),
    "repeat":tr(f"計測量 ×{session.repeats}  (切替)",f"Sample size ×{session.repeats} (cycle)"),
    "search":tr("キャラ検索  Ctrl+F","Find character  Ctrl+F"),
    "character_back":tr("キャラ一覧","Characters"),
    "character_role":tr("メイン (切替)" if session.character_role=="main" else "サブ (切替)",session.character_role.upper()+" (switch)"),
    "character_view:opponents":tr("相性","Matchups"),
    "character_view:builds":tr("編成","Builds"),
    "character_view:allies":tr("相棒","Partners"),
    "character_view:stats":tr("戦績詳細","Stats"),
    "enemy_role":tr("相手メイン (切替)" if session.enemy_role=="main" else "相手サブ (切替)","Enemy "+session.enemy_role+" (switch)"),
    "pause":tr("中断" if session.busy else "再開","Pause" if session.busy else "Resume"),
    "view_precise":tr("精密結果","Precise data"),"view_quick":tr("速報結果","Quick data"),
    "tab_finals":tr("総合ランキング","Final ranking"),
    "tab_qualifiers":tr("予選全編成","All qualifiers"),
    "tab_roles":tr("キャラ分析","Character stats"),
    "tab_matchup":tr("相性マトリクス","Matchup matrix"),
    "tab_analytics":tr("詳細分析","Deep analytics"),
    "tab_matches":tr("全試合ログ","Match log"),
    "tab_history":tr("計測履歴","History"),
    "phase":tr("予選データに切替" if session.role_phase=="final" else "本戦データに切替",
               "View qualifiers" if session.role_phase=="final" else "View finals"),
    "prev":"◀","next":"▶","back":tr("戻る  ESC","Back  ESC")}
  view_names={"time":tr("勝利時間","Win time"),"break":tr("Break分析","Break stats"),
              "scoring":tr("得点条件","Score factors"),"conceding":tr("失点条件","Concede factors"),
              "damage":tr("ダメージ","Damage"),"skills":tr("スキル・返球","Skill / return")}
  sort_names={"rank":tr("標準順位","Default rank"),"win_rate":tr("勝率","Win rate"),
              "fast_win":tr("最速勝利","Fastest win"),"mean_win":tr("平均勝利秒","Mean win time"),
              "self_break":tr("自Break率","Own break rate"),"opp_break":tr("敵Break率","Enemy break rate"),
              "conversion":tr("返球成功率","Conversion"),"hp":tr("残HP差","HP difference")}
  labels.update({"filter_main":tr("メイン: ","Main: ")+(session.main_filter or tr("全て","All")),
                 "filter_sub":tr("サブ: ","Sub: ")+(session.sub_filter or tr("全て","All")),
                 "filter_sort":tr("並べ替え: ","Sort: ")+sort_names[session.sort_key],
                 "filter_view":view_names[session.analysis_view],
                 "scope":tr({"team":"編成","main":"メイン","sub":"サブ"}[session.analysis_scope],session.analysis_scope.upper()),
                 "direction":"↑↓" if session.sort_reverse else "↓↑",
                 "reset_filter":tr("リセット","Reset"),
                 "detail_back":tr("一覧へ","List"),"detail_log":tr("全試合ログ","Full match log"),
                 "detail_mode":tr("相手別" if session.detail_mode=="matches" else "個別対戦","By opponent" if session.detail_mode=="matches" else "By match"),
                 "unfilter_matches":tr("全試合に戻す","All matches"),"match_back":tr("試合ログに戻る","Back to log")})
  controls=session.controls()
  for i,(action,box,enabled) in enumerate(controls):
    if action.startswith(("history:","team:","match:","pick:")) or action in ("filter_cancel","filter_prev","filter_next"):
      continue
    if action not in labels:
      continue
    selected=(action=="tab_"+session.tab or
              action=="character_view:"+session.character_view and session.character is not None or
              action=="view_precise" and meta.get("mode")=="precise" or
              action=="view_quick" and meta.get("mode")=="quick")
    button(box,labels[action],enabled,selected,i==session.focus,
           GOLD if action=="precise" else CYAN)
  if data:
    mode=tr("精密","PRECISE") if meta["mode"]=="precise" else tr("速報","QUICK")
    text(f"{mode} ×{meta.get('repeats',1)}   {meta['date'][:16].replace('T',' ')}",356,171,TEXT,m,width=388)
    fp=meta.get("fingerprint","")
    stale=fp!=session.code
    stamp=tr("ルール更新前の結果","Older game rules") if stale else tr("現在のルール","Current rules")
    text(stamp,356,191,GOLD if stale else MUTED,s)
    if meta.get("baseline"):
      text(tr("基準: ","Baseline: ")+meta["baseline"][:15],750,175,MUTED,s,width=416)
      text(tr("同一対戦カードでの勝率差","Delta: identical fixtures"),750,191,MUTED,s,width=416)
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
      text(row["mode"].upper()+f" ×{row.get('repeats',1)}",270,y,CYAN if row["mode"]=="quick" else GOLD)
      text(f"{row['done']}/{row['total']}",427,y)
      text(status_names.get(row["state"],row["state"]),600,y,GREEN if row["complete"] else MUTED,width=205)
      text(f"{row['elapsed']:.0f}s",820,y)
      text((row["baseline"] or "—")[:15],936,y,MUTED)
    if not session.history:
      text(tr("まだ計測履歴がありません。","No calculation history yet."),600,420,MUTED,m,align="center")
  elif not data:
    rect((32,274,1136,354),PANEL,EDGE)
    text(tr("データがありません","NO RANKING DATA"),600,375,CYAN,l,align="center")
    text(tr(f"右上の精密計測で全{len(TEAMS):,}編成を比較します。",f"Start a precise run to evaluate all {len(TEAMS):,} teams."),
         600,438,TEXT,m,align="center")
    text(tr("完了後に速報計測が解放されます。結果はPC内に自動保存されます。",
            "Quick mode unlocks after a precise run. All results are saved locally."),600,477,MUTED,s,align="center")
  elif tab in ("finals","qualifiers"):
    rows=session.rows()
    if tab=="qualifiers" and not data["qualifiers"]:
      text(tr("速報には予選がありません。精密結果を表示してください。",
              "Quick runs have no qualifiers. Open precise data."),600,421,MUTED,m,align="center")
    else:
      if not rows:
        text(tr("条件に一致する編成がありません","No matching teams"),600,420,MUTED,m,align="center")
      text(f"{len(rows):,} teams",710,278,MUTED,s,width=170)
      headers([(tr("順位","Rank"),45),(tr("メイン","Main"),112),(tr("サブ1","Sub 1"),278),
               (tr("サブ2","Sub 2"),445),(tr("勝-敗-分","W-L-D"),611),(tr("勝率","Rate"),705),
               (tr("HP差","HP diff"),891),(tr("秒","Sec"),996),
               (tr("通過","Final") if tab=="qualifiers" else tr("同条件差","vs same") if meta["mode"]=="quick" else tr("試合","Games"),1070)])
      for i,row in enumerate(rows[session.page*PAGE_SIZE:(session.page+1)*PAGE_SIZE]):
        y=329+i*26
        table_row(y,i)
        if any(j==session.focus and a=="team:"+str(row["team"]) for j,(a,_,_) in enumerate(controls)):
          pg.draw.rect(screen,CYAN,(32,y-12,1136,24),1,border_radius=3)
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
  elif tab=="roles" and session.character:
    draw_character(session,data,controls,text,rect,line,headers,rate_bar,tr,s,m,pg,screen)
  elif tab=="roles":
    key="qualifier_roles" if session.role_phase=="qualifier" else "roles"
    text(tr("キャラをクリックして詳細へ / 重複除外・勝率順","Click a character for details / mirrors excluded"),
         310,283,MUTED,s,width=620)
    for n,role in enumerate(("main","sub")):
      x=32+n*574
      rect((x,315,560,310),PANEL,EDGE)
      text(tr("メイン","MAIN") if role=="main" else tr("サブ","SUB"),x+18,334,CYAN,m)
      text("W-L-D",x+241,334,MUTED)
      text(tr("勝率","WR"),x+340,334,MUTED)
      text(tr("HP差","HP"),x+485,334,MUTED)
      for i,row in enumerate(data[key][role][session.page*MATRIX_PAGE:(session.page+1)*MATRIX_PAGE],session.page*MATRIX_PAGE):
        y=363+(i%MATRIX_PAGE)*28
        action=f"character:{role}:{row['character']}"
        if any(j==session.focus and a==action for j,(a,_,_) in enumerate(controls)):
          pg.draw.rect(screen,CYAN,(x+4,y-13,552,26),1,border_radius=4)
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
    chunks=max(1,(len(names)+MATRIX_PAGE-1)//MATRIX_PAGE)
    row_page,col_page=divmod(session.page,chunks)
    row_names=names[row_page*MATRIX_PAGE:(row_page+1)*MATRIX_PAGE]
    col_names=names[col_page*MATRIX_PAGE:(col_page+1)*MATRIX_PAGE]
    text(tr("行のメインが列のメインに勝った割合 / — は未対戦",
            "Row main win rate versus column main / — means no matchup"),32,286,MUTED,s,width=870)
    x0,y0,cw,ch=187,333,108,29
    for j,b in enumerate(col_names):
      text(b,x0+j*cw+cw//2,y0-13,SKILL_COLORS.get(b,TEXT),s,width=cw-4,align="center")
    for i,a in enumerate(row_names):
      text(a,43,y0+i*ch+ch//2,SKILL_COLORS.get(a,TEXT),s,width=135)
      for j,b in enumerate(col_names):
        v=matrix[a].get(b)
        rate=v["rate"] if v else None
        color=(39,61+int(rate*.8),63+int(rate*.4)) if rate is not None and rate>=50 else (
            (64+int((50-rate)*1.4),40,54) if rate is not None else (24,33,46))
        box=(x0+j*cw,y0+i*ch,cw-3,ch-3)
        rect(box,color,radius=3)
        text(f"{rate:.0f}%" if rate is not None else "—",box[0]+(cw-3)//2,box[1]+(ch-3)//2,
             TEXT if v else MUTED,s,align="center")
  elif tab=="analytics":
    draw_analytics(session,data,controls,text,rect,line,headers,table_row,rate_bar,tr,s,m,teams,pg,screen)
  elif tab=="matches":
    if session.detail_match is not None:
      row=next((r for r in data["matches"] if r["id"]==session.detail_match),None)
      if row:
        winner={1:"L",2:"R",None:"DRAW"}[row["winner"]]
        text(f"{row['id']}   {winner}   {row['seconds']:.2f}s",214,280,CYAN,m,width=500)
        text(team_text(row["left"])+"  vs  "+team_text(row["right"]),32,310,TEXT,s,width=1136)
        headers([(tr("秒","Seconds"),45),(tr("イベント","Event"),174),
                 (tr("攻撃→防御","Attacker → target"),360),(tr("HP減少 / Shield","HP loss / shield"),570),
                 (tr("着弾条件","Observed factors"),785)],y=336)
        events=session.match_events()
        for i,event in enumerate(events[session.page*PAGE_SIZE:(session.page+1)*PAGE_SIZE]):
          y=365+i*22
          # 12 rows end at y=607; leave footer clear.
          text(f"{event['time']:.2f}",45,y,MUTED)
          text(event["kind"].upper(),174,y,CYAN if event["kind"]=="castle" else GOLD)
          text(f"{event.get('attacker','—')} → {event['target']}",360,y)
          text(f"{event.get('hp_damage',0):.1f} / {event.get('shield',0):.1f}",570,y)
          text(" / ".join(event.get("tags",[])),785,y,width=372)
        if not events:
          text(tr("詳細イベントなし（旧データでは未計測）","No recorded events (older data may lack telemetry)"),600,430,MUTED,m,align="center")
    else:
      if session.match_team is not None:
        text(team_text(session.match_team),255,284,CYAN,s,width=850)
      headers([(tr("段階","Phase"),40),(tr("左編成","Left team"),120),
               (tr("右編成","Right team"),480),(tr("勝者","Winner"),840),
               (tr("残HP","HP left/right"),920),("sec",1082)])
      for i,row in enumerate(session.rows()[session.page*PAGE_SIZE:(session.page+1)*PAGE_SIZE]):
        y=329+i*26
        table_row(y,i)
        if any(j==session.focus and a=="match:"+row["id"] for j,(a,_,_) in enumerate(controls)):
          pg.draw.rect(screen,CYAN,(32,y-12,1136,24),1,border_radius=3)
        text("Q" if row["phase"]=="qualifier" else "F",45,y,MUTED)
        text(team_text(row["left"]),120,y,width=350)
        text(team_text(row["right"]),480,y,width=350)
        text({1:"L",2:"R",None:"DRAW"}[row["winner"]],840,y,CYAN)
        text(f"{row['hp1']*100:.0f} / {row['hp2']*100:.0f}%",920,y)
        text(f"{row['seconds']:.1f}",1082,y,MUTED)

  if session.error:
    text(session.error,32,641,RED,s,width=1136)
  elif not session.precise:
    text(tr("速報には現在のキャラ構成で精密計測が必要です。旧データは履歴から閲覧可能。",
            "Quick needs a precise run with the current roster. Old data stays in history."),32,641,GOLD)
  elif tab=="analytics" and session.detail_team is None and session.analysis_view in ("break","scoring","conceding","damage","skills") and data:
    pass  # The view displays its own definitions in this footer.
  else:
    text(tr("矢印: ボタン選択・ページ移動   Enter: 決定   Esc: 戻る",
            "Arrows: select / page   Enter: confirm   Esc: back"),32,641,MUTED)
  text(str(session.root),32,681,MUTED,s,width=495)
  text(f"{session.page+1} / {session.pages}",802,681,TEXT,s,align="right")

  if session.filter_open=="search":
    rect((92,118,1016,490),(17,27,42),CYAN,12)
    text(tr("キャラ名検索（英語）","Find character (English)"),124,156,CYAN,m)
    rect((124,192,952,52),BG,CYAN,8)
    text(session.search_query+"|" if session.search_query else tr("例: Speed, Rain, Grim ...","e.g. Speed, Rain, Grim ..."),143,218,TEXT if session.search_query else MUTED,m,width=915)
    matches=session.search_matches()
    text(tr(f"{len(matches)}件  /  Enter: 開く",f"{len(matches)} results  /  Enter: open"),124,256,MUTED,s)
    if not matches:
      text(tr("一致するキャラがありません","No matching characters"),600,377,MUTED,m,align="center")
    for i,(action,box,enabled) in enumerate(controls):
      if action.startswith("search_result:"):
        button(box,action.split(":",1)[1],True,False,i==session.focus)
      elif action=="filter_cancel":
        button(box,tr("閉じる","Close"),True,False,i==session.focus)
      elif action in ("filter_prev","filter_next"):
        button(box,"◀" if action=="filter_prev" else "▶",enabled,False,i==session.focus)
  elif session.filter_open:
    rect((92,118,1016,490),(17,27,42),CYAN,12)
    text(tr("条件を選択","Choose filter"),124,156,CYAN,m)
    names={"__all__":tr("すべて","All"),**sort_names,**view_names}
    for i,(action,box,enabled) in enumerate(controls):
      if action.startswith("pick:"):
        value=action[5:]
        button(box,names.get(value,value),enabled,False,i==session.focus)
      elif action=="filter_cancel":
        button(box,tr("閉じる","Close"),enabled,False,i==session.focus)
      elif action in ("filter_prev","filter_next"):
        button(box,"◀" if action=="filter_prev" else "▶",enabled,False,i==session.focus)


def draw_character(session,data,controls,text,rect,line,headers,rate_bar,tr,s,m,pg,screen):
  profile=session.profile()
  name=session.character
  overview=profile.get("overview") or {}
  role=session.character_role
  details=next((r for r in session.analysis_data().get(role,[]) if r["id"]==name),{})
  def fmt(v,suffix="",dec=1):
    return "—" if v is None else f"{v:.{dec}f}{suffix}"
  text(name,157,281,SKILL_COLORS.get(name,CYAN),m,width=282)
  cards=[
    (tr("役割別順位","Role rank"),str(overview.get("rank","—"))),
    (tr("勝率","Win rate"),fmt(overview.get("rate"),"%")),
    (tr("試合数","Matches"),str(overview.get("games","—"))),
    (tr("勝-敗-分","W-L-D"),f"{overview['wins']}-{overview['losses']}-{overview['draws']}" if overview else "—"),
    (tr("平均勝利","Mean win"),fmt(details.get("wins",{}).get("mean"),"s")),
    (tr("残HP差","HP difference"),fmt(100*overview["hp_diff"],"%") if overview else "—"),
  ]
  for i,(label,value) in enumerate(cards):
    x=32+i*189
    rect((x,314,181,64),PANEL,EDGE)
    text(label,x+10,331,MUTED,s,width=161)
    text(value,x+10,357,CYAN,m,width=161)
  view=session.character_view
  if view=="stats":
    text(tr("キャラ採用試合の詳細集計 / 同じ役割のミラーを除外","Detailed role metrics / same-role mirrors excluded"),32,402,MUTED)
    win=details.get("wins",{})
    keys=[
      (tr("最速勝利","Fastest win"),fmt(win.get("min"),"s")),
      (tr("勝利中央値","Median win"),fmt(win.get("median"),"s")),
      (tr("最遅勝利","Slowest win"),fmt(win.get("max"),"s")),
      (tr("平均敗北","Mean loss"),fmt(details.get("losses",{}).get("mean"),"s")),
      (tr("自Break率","Own Break rate"),fmt(details.get("self_break_rate"),"%")),
      (tr("敵Break率","Enemy Break rate"),fmt(details.get("opp_break_rate"),"%")),
      (tr("返球→敵城到達率","Return conversion"),fmt(details.get("self_conversion"),"%")),
      (tr("自Break回数/戦","Own Breaks/game"),fmt(details.get("self_breaks"))),
      (tr("城ダメージ/戦","Castle damage/game"),fmt(details.get("self_castle_hp"))),
      (tr("被城ダメージ/戦","Castle HP lost/game"),fmt(details.get("opp_castle_hp"))),
      (tr("爆発 / 毒ダメージ/戦","Blast / poison damage/game"),fmt(details.get("self_blast_hp"))+" / "+fmt(details.get("self_poison_hp"))),
      (tr("回復量/戦","Healing/game"),fmt(details.get("self_healed"))),
    ]
    for i,(label,value) in enumerate(keys):
      x=32+(i%4)*284
      y=420+(i//4)*65
      rect((x,y,276,58),PANEL,EDGE)
      text(label,x+12,y+17,MUTED,s,width=252)
      text(value,x+12,y+39,TEXT,m,width=252)
    return
  rows=session.character_rows()
  title={
    "opponents":tr("有利・不利相性  /  実測勝率とサンプル数","Opponent matchups / observed win rate and sample size"),
    "builds":tr("採用編成の勝率順  /  クリックで編成詳細","Best measured builds / click to inspect"),
    "allies":tr("相棒キャラ  /  同時採用した試合の勝率","Partner characters / win rate when used together")
  }[view]
  text(title,32,400,CYAN,s,width=880)
  first=tr("編成（メイン / サブ1 / サブ2）","Build (main / sub 1 / sub 2)") if view=="builds" else tr("相手キャラ","Opponent") if view=="opponents" else tr("相棒キャラ / 役割","Partner / role")
  headers([(first,44),("W-L-D",423),(tr("試合数","Games"),563),(tr("勝率","Win rate"),652),
           (tr("残HP差","HP diff"),924),(tr("平均秒","Mean sec"),1060)],y=421)
  for i,r in enumerate(rows[session.page*CHARACTER_PAGE:(session.page+1)*CHARACTER_PAGE]):
    y=446+i*22
    rect((32,y-10,1136,21),(25,36,53) if i%2==0 else (19,28,41),radius=3)
    if view=="builds":
      label=" / ".join(data["teams"][r["team"]])
      action="character_team:"+str(r["team"])
      color=TEXT
    else:
      label=r["name"]+(("  ·  "+r["role"].upper()) if view=="allies" else "")
      action=f"character:{r['role'] if view=='allies' else session.enemy_role}:{r['name']}"
      color=SKILL_COLORS.get(r["name"],TEXT)
    if any(j==session.focus and a==action for j,(a,_,_) in enumerate(controls)):
      pg.draw.rect(screen,CYAN,(32,y-10,1136,21),1,border_radius=3)
    text(label,44,y,color,s,width=365)
    text(f"{r['wins']}-{r['losses']}-{r['draws']}",423,y,width=128)
    text(r["games"],563,y,MUTED)
    text(fmt(r["rate"],"%"),652,y,GREEN if r["rate"]>50 else RED if r["rate"]<50 else TEXT)
    rate_bar(r["rate"],725,y,173)
    text(fmt(100*r["hp_diff"],"%"),924,y,GREEN if r["hp_diff"]>=0 else RED)
    text(fmt(r["seconds"],"s"),1060,y)
  if not rows:
    text(tr("この条件の試合データなし","No matches for this selection"),600,521,MUTED,m,align="center")
  # Rows are sorted by observed win rate, not an inference of causal power.
  if view=="opponents":
    text(tr("緑: 勝率50%超 / 赤: 50%未満。未対戦は省略。小標本・編成差に注意。",
            "Green >50%, red <50%. Untested opponents omitted; small samples/build differences matter."),32,626,MUTED,s,width=1136)
  elif view=="allies":
    text(tr("同時採用の観測結果。相棒単独の効果ではありません。","Observed co-use results, not an isolated partner effect."),32,626,MUTED,s,width=1136)


def draw_analytics(session,data,controls,text,rect,line,headers,table_row,rate_bar,tr,s,m,teams,pg,screen):
  stats=session.analysis_data()
  rows=session.rows()
  def fmt(v,suffix="",precision=1):
    return "—" if v is None else f"{v:.{precision}f}{suffix}"
  def label(row):
    return " / ".join(teams[row["id"]]) if session.analysis_scope=="team" else row["id"]
  def win_rate(row):
    return 100*(row["wins"]["count"]+.5*row["draws"])/max(1,row["games"])
  if session.detail_team is not None:
    tid=session.detail_team
    row=next((r for r in stats["team"] if r["id"]==tid),None)
    if row is None:
      text(tr("この段階のデータなし","No data for this phase"),600,400,MUTED,m,align="center")
      return
    text(" / ".join(teams[tid]),169,285,TEXT,m,width=480)
    win=row["wins"]
    metrics=[(tr("勝率","Win rate"),fmt(win_rate(row),"%")),
             (tr("最速勝利","Fastest win"),fmt(win["min"],"s")),
             (tr("平均勝利","Mean win"),fmt(win["mean"],"s")),
             (tr("中央値","Median win"),fmt(win["median"],"s")),
             (tr("自Break率","Own break rate"),fmt(row.get("self_break_rate"),"%")),
             (tr("敵Break率","Enemy break rate"),fmt(row.get("opp_break_rate"),"%"))]
    for i,(name,value) in enumerate(metrics):
      x=32+i*189
      rect((x,316,181,62),PANEL,EDGE)
      text(name,x+10,332,MUTED,s)
      text(value,x+10,356,CYAN,m)
    text(tr("勝利時間分布（試合数）","Win time distribution (games)"),32,396,MUTED,s)
    hist=win["hist"]
    max_count=max(1,max(hist,default=0))
    for i,bound in enumerate(BINS):
      x=35+i*91
      rect((x,421,77,8),(39,55,73),radius=3)
      if hist[i]:
        rect((x,421,round(77*hist[i]/max_count),8),GREEN,radius=3)
      text(f"{BINS[i-1] if i else 0}–{bound}s",x,443,MUTED,s,width=82)
      text(str(hist[i]),x+75,429,TEXT,s,align="right")
    text(tr("得点 / 失点時の条件（重複あり）","Scoring / conceding factors (overlap)"),606,396,MUTED,s)
    factors=("break","smash","spin","haste","open_lane","flinch")
    for i,k in enumerate(factors):
      x=606+i*94
      text(k.replace("_"," "),x,418,MUTED,s,width=90)
      a=row.get("causes",{}).get(k)
      b=row.get("against",{}).get(k)
      text(f"{a}/{b}" if a is not None else "—",x,443,CYAN,s)
    if session.detail_mode=="opponents":
      headers([(tr("相手メイン","Opponent main"),42),(tr("勝-敗-分","W-L-D"),350),
               (tr("勝率","Win rate"),528),(tr("残HP差","HP diff"),850),
               (tr("平均秒","Mean sec"),1030)],y=466)
      for i,r in enumerate(session.opponent_stats()[session.page*6:(session.page+1)*6]):
        y=493+i*21
        text(r["name"],42,y,width=290)
        text(f"{r['wins']}-{r['losses']}-{r['draws']}",350,y)
        text(fmt(r["rate"],"%"),528,y,GREEN if r["rate"]>=50 else RED)
        rate_bar(r["rate"],624,y,185)
        text(fmt(100*r["hp"]/r["n"],"%"),850,y)
        text(fmt(r["time"]/r["n"],"s"),1030,y)
      return
    headers([(tr("相手編成","Opponent team"),42),(tr("結果","Result"),476),
             (tr("試合時間","Seconds"),572),(tr("自/敵Break","Own/enemy break"),715),
             (tr("自/敵到達","Own/enemy hits"),865),(tr("残HP率","HP left"),1032)],y=466)
    for i,r in enumerate(rows[session.page*6:(session.page+1)*6]):
      y=493+i*21
      side=1 if r["left"]==tid else 2
      opp=r["right" if side==1 else "left"]
      result="WIN" if r["winner"]==side else "DRAW" if r["winner"] is None else "LOSS"
      text(" / ".join(teams[opp]),42,y,width=418)
      text(result,476,y,GREEN if result=="WIN" else RED if result=="LOSS" else MUTED)
      text(fmt(r["seconds"],"s"),572,y)
      tele=r.get("telemetry")
      if tele:
        a,b=tele["players"][side-1],tele["players"][2-side]
        text(f"{len(a['break_times'])} / {len(b['break_times'])}",715,y)
        text(f"{a['castle_hits']} / {b['castle_hits']}",865,y)
      else:
        text("—",715,y);text("—",865,y)
      text(fmt(100*r[f"hp{side}"],"%"),1032,y)
    return
  view=session.analysis_view
  start=session.page*PAGE_SIZE
  selected=rows[start:start+PAGE_SIZE]
  if not rows:
    text(tr("条件に一致するデータがありません","No matching data"),600,420,MUTED,m,align="center")
    return
  prefix=[(tr("編成 / キャラ","Team / character"),44),(tr("勝率","Win rate"),422)]
  columns={
      "time":[(tr("最速","Fastest"),530),(tr("平均","Mean"),639),(tr("中央値","Median"),748),(tr("最遅","Slowest"),857),(tr("敗北平均","Loss avg"),966),(tr("勝数","Wins"),1091)],
      "break":[(tr("自率","Own %"),530),(tr("敵率","Enemy %"),639),(tr("自回数","Own #"),748),(tr("敵回数","Enemy #"),857),(tr("自時間%","Own time"),966),(tr("敵時間%","Enemy time"),1071)],
      "scoring":[("Break",530),("Smash",625),("Spin",710),("Haste",790),("Lane",870),("Flinch",952),("Wall",1032),("#",1111)],
      "conceding":[("Break",530),("Smash",625),("Spin",710),("Haste",790),("Lane",870),("Flinch",952),("Wall",1032),("#",1111)],
      "damage":[(tr("城HP","Castle HP"),530),(tr("爆発HP","Blast HP"),620),(tr("毒HP","Poison HP"),710),(tr("被城HP","Taken HP"),800),(tr("腐食上限","Corroded"),890),(tr("自己減少","Self loss"),980),(tr("回復","Healed"),1070)],
      "skills":[(tr("返球","Returns"),530),(tr("通過率","Converted"),635),(tr("Spin","Spin"),740),(tr("Smash","Smash"),825),("Sub1",925),("Sub2",1007),("Main",1090)]
  }
  if view in ("scoring","conceding"):
    prefix=[(tr("編成 / キャラ","Team / character"),44),(tr("勝率","Win rate"),375)]
    columns[view]=[(name,450+i*72) for i,name in enumerate(("Break","Flinch","Smash","Spin","Haste","SpdSpin","Wall","Lane","Other","#"))]
  headers(prefix+columns[view],y=304)
  for i,row in enumerate(selected):
    y=329+i*26
    table_row(y,i)
    if session.analysis_scope=="team" and any(j==session.focus and a=="team:"+str(row["id"]) for j,(a,_,_) in enumerate(controls)):
      pg.draw.rect(screen,CYAN,(32,y-12,1136,24),1,border_radius=3)
    compact=view in ("scoring","conceding")
    text(label(row),44,y,width=320 if compact else 365)
    rate=win_rate(row)
    text(fmt(rate,"%"),375 if compact else 422,y,GREEN if rate>=50 else MUTED)
    if view=="time":
      values=[fmt(row["wins"][k],"s") for k in ("min","mean","median","max")]+[fmt(row["losses"]["mean"],"s"),str(row["wins"]["count"])]
    elif view=="break":
      values=[fmt(row.get(k),"%") for k in ("self_break_rate","opp_break_rate")]+[
        fmt(row.get(k)) for k in ("self_breaks","opp_breaks")]+[fmt(row.get(k),"%") for k in ("self_break_time","opp_break_time")]
    elif view in ("scoring","conceding"):
      total=row.get("castle_events" if view=="scoring" else "against_events")
      factors=row.get("causes" if view=="scoring" else "against",{})
      values=[fmt(100*factors.get(k,0)/total,"% ",0) if total else "—"
              for k in ("break","flinch","smash","spin","haste","speed_spin","wall","open_lane","other")]+[str(total) if total is not None else "—"]
    elif view=="damage":
      values=[fmt(row.get(k)) for k in ("self_castle_hp","self_blast_hp","self_poison_hp","opp_castle_hp","self_corrosion_max_hp","self_self_hp","self_healed")]
    else:
      values=[fmt(row.get("self_returns")),fmt(row.get("self_conversion"),"%"),fmt(row.get("self_spins")),fmt(row.get("self_smashes")),
              *[fmt(v) for v in row.get("self_skills",[None]*3)]]
    for (_,x),v in zip(columns[view],values):
      text(v,x,y,width=68 if compact else 92)
  if view in ("scoring","conceding"):
    text(tr("着弾時に観測された条件の割合（複数該当あり。因果関係の断定ではない）",
            "Observed castle-impact conditions may overlap; not a proof of causation."),32,642,MUTED,s,width=1136)
  elif view=="break":
    text(tr("率＝1回以上Breakした試合の割合、回数＝1試合平均、時間%＝試合時間に占める割合",
            "Rate = matches with a break; count = per game; time = share of match time."),32,642,MUTED,s,width=1136)
  elif view=="damage":
    text(tr("1試合平均の実HP変動。腐食上限＝自分の最大HP減少、自己減少＝自身の更新中の純減少。",
            "Per game, actual HP change. Corroded = own max HP loss; self loss = net loss during own update."),32,642,MUTED,s,width=1136)
  elif view=="skills":
    text(tr("通過率＝登録返球が相手城への到達につながった割合。他は1試合平均。",
            "Conversion = registered returns reaching enemy castle; other values per game."),32,642,MUTED,s,width=1136)
