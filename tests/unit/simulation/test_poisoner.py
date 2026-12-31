import unittest
from smash_demo.shared.simulation import Ball, Player
from smash_demo.shared.simulation.abilities.poisoner import (poison_attack, advance_poison_ball, emit_poison_gas, schedule_poison, pending_poison_ticks)
from smash_demo.shared.simulation.player_timers import advance_player_timers
from smash_demo.shared.rules.skills import POISON_GAS_RADIUS, POISON_GAS_DURATION
from smash_demo.server.snapshot.snapshot_builder import SnapshotManager
from smash_demo.shared.protocol import Message, MessageType, encode_message, decode_message, MAX_DATAGRAM_SIZE


class PoisonerTests(unittest.TestCase):
  def setUp(self):
    self.p=Player(1,200,350,None,{},[],None,fixed_team=["Haste","Power","Poisoner"])
    self.q=Player(2,1000,350,None,{},[],None,fixed_team=["Speed","Giant","Rainbless"])
    self.b=Ball(None)
    self.players=(self.p,self.q)

  def advance(self,seconds):
    before=self.b.elapsed
    self.b.elapsed+=seconds
    advance_poison_ball(self.b,self.players,before)

  def test_passive_snapshot_and_global_seconds(self):
    p,q,b=self.p,self.q,self.b
    self.assertEqual((p.current_atk,p.current_mag,p.max_stamina),(10,16,50))
    b.elapsed=.4
    poison_attack(b,p,q)
    self.assertEqual(b.poison_pending[2],{t:{1:4} for t in (2,3,4,5)})
    p.use_skill(0,b) # MAG +9 does not change previously snapshotted damage.
    poison_attack(b,p,q)
    self.assertEqual(p.poison_passive_cd,30)
    hp=q.hp
    self.advance(.6)
    self.assertEqual(q.hp,hp)
    self.advance(1)
    self.assertEqual(q.hp,hp-4)
    self.advance(3)
    self.assertEqual(q.hp,hp-16)
    self.assertFalse(b.poison_pending[2])

  def test_main_buff_overlap_and_cooldown(self):
    p,q,b=self.p,self.q,self.b
    p.stamina=25
    p.hp=60
    poison_attack(b,p,q)  # MAG16: four damage per tick.
    self.advance(1)
    self.assertEqual(q.hp,q.max_hp-4)
    p.use_skill(0,b)  # Haste MAG buff must not alter existing snapshots.
    p.use_skill(2,b)
    self.assertEqual((p.poison_main_timer,p.slot_cooldowns[2],p.poison_passive_cd),(7,21,0))
    self.assertEqual((p.hp,p.max_hp,p.max_hp_ceiling,p.current_atk,p.current_def,p.current_mag,p.upr,p.max_stamina,p.stamina),
                     (62.5,125,125,11,9,26,116,52,27))
    self.assertEqual(b.poison_pending[2],{t:{1:6.0} for t in (2,3,4)})
    self.assertEqual(q.hp,q.max_hp-4)  # No retroactive damage to ticks already dealt.
    b.elapsed=1.25
    poison_attack(b,p,q)  # MAG26: floor(26/4) * 1.5 = 9.0.
    self.assertEqual(b.poison_pending[2][2],{1:6.0})
    self.assertEqual(b.poison_pending[2][3],{1:9.0})
    p.stamina=52
    advance_player_timers(p,7)
    self.assertEqual((p.current_atk,p.current_def,p.current_mag,p.upr,p.max_stamina,p.stamina),(10,8,16,108,50,50))
    self.assertEqual((p.hp,p.max_hp,p.max_hp_ceiling,p.slot_cooldowns[2]),(62.5,120,120,14))
    self.advance(4.75)
    self.assertEqual(q.hp,q.max_hp-4-6.0-9.0*4)  # Amplified snapshot persists past expiry.

  def test_main_existing_poison_only_owned_and_overlap(self):
    p,q,b=self.p,self.q,self.b
    ally=Player(3,200,300,None,{},[],None,side=1,fixed_team=["Poisoner","Haste","Speed"],
                health=p.health,health_limit=p.health_limit,shields=p.shields)
    p.teammate,ally.teammate=ally,p
    p.initial_max_hp=ally.initial_max_hp=240
    p.health_limit[0]=p.hp=240
    self.players=(p,q,ally)
    # Ally's six would win before main; own four overtakes after doubling.
    schedule_poison(b,p,q,4,4,0)
    schedule_poison(b,ally,q,6,4,0)
    schedule_poison(b,q,p,5,4,0)
    p.use_skill(2,b)
    self.assertEqual(b.poison_pending[2][1],{1:6.0,3:6})
    self.assertEqual(b.poison_pending[1][1],{2:5})
    self.assertEqual((p.max_hp,ally.max_hp,p.max_hp_ceiling,ally.max_hp_ceiling),(245,245,245,245))
    p.apply_corrosion(2)
    self.advance(1)
    self.assertEqual(q.hp,q.max_hp-6.0)
    self.assertEqual(p.hp,238)
    advance_player_timers(p,7)
    self.assertEqual((p.max_hp,ally.max_hp,p.max_hp_ceiling,ally.max_hp_ceiling),(238,238,240,240))
    self.assertEqual(p.hp,238)

  def test_gas_and_sub(self):
    p,q,b=self.p,self.q,self.b
    p.use_skill(2,b)
    b.x=b.geometry.field_right-POISON_GAS_RADIUS/2
    emit_poison_gas(b,[p],0)
    self.advance(1)
    self.assertEqual(b.poison_pending[2],{t:{1:6.0} for t in (2,3,4,5)})
    self.advance(1)
    self.assertEqual(q.hp,q.max_hp-6.0)
    self.advance(2)
    self.assertEqual(b.poison_clouds,[])
    sub=Player(1,200,350,None,{},[],None,fixed_team=["Poisoner","Haste","Speed"])
    b=Ball(None)
    sub.use_skill(0,b)
    poison_attack(b,sub,q)
    self.assertEqual(sub.poison_sub_timer,0)
    self.assertEqual(b.poison_pending[2],{t:{1:3} for t in (1,2,3)})

  def test_shield_and_shared_hp_single_tick(self):
    p,q,b=self.p,self.q,self.b
    q.hp-=10
    q.add_shield(8,5)
    poison_attack(b,p,q)
    hp=q.hp
    extra=Player(4,1000,300,None,{},[],None,side=2,fixed_team=["Power","Rainbless","Speed"],health=q.health,health_limit=q.health_limit,shields=q.shields)
    self.players=(p,q,extra)
    self.advance(1)
    self.assertEqual((q.hp,q.shield_amount),(hp,4))
    self.advance(2)
    self.assertEqual(q.hp,hp-4)

  def test_ex_observes_remaining_poison_without_mutable_schedule(self):
    from smash_demo.shared.simulation.cpu_ex.perception import Perception
    p,q,b=self.p,self.q,self.b
    poison_attack(b,p,q)
    self.advance(1)
    view=Perception().observe(b,q)
    self.assertFalse(hasattr(view,"poison_pending"))
    self.assertEqual(pending_poison_ticks(view,p),3)
    self.assertEqual(pending_poison_ticks(view,q),0)
    self.advance(1)
    self.assertEqual(pending_poison_ticks(view,p),3)
    self.assertEqual(pending_poison_ticks(b,p),2)

  def test_full_cloud_snapshot_within_datagram(self):
    p,q,b=self.p,self.q,self.b
    q=Player(2,1000,350,None,{},[],None,fixed_team=["Drinker","Haste","Poisoner"])
    p.use_skill(2,b); q.use_skill(2,b)
    b.elapsed=3
    b.poison_clouds=[[100+i*10,100+i*4,pid,3.05+i*.14] for pid in (1,2) for i in range(21)]
    b.poison_until=[5,7]
    b.damage_popups=[[100,200,4,0.1]]*4
    for player in (p,q):
      player.hp-=20
      player.add_shield(4,5)
    room={"match_id":b"a"*16,"phase":"playing","winner_pid":None,"players":[p,q],"ball":b}
    payload=SnapshotManager.payload(room,{"last_seq":0,"ack":0},5)
    msg=Message(MessageType.SNAPSHOT,10000,payload,session_id=b"b"*16,ack=10000,server_tick=5)
    encoded=encode_message(msg)
    self.assertLessEqual(len(encoded),MAX_DATAGRAM_SIZE)
    decoded=decode_message(encoded).payload
    self.assertEqual(len(decoded["ball"]["poison_clouds"]),42)
    self.assertEqual(decoded["ball"]["poison_until"],[5,7])
    self.assertEqual(decoded["players"][0]["poison_main_timer"],7)
    self.assertEqual(decoded["players"][0]["max_hp"],125)
