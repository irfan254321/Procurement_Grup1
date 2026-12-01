"""Public actor metadata restores animations without exposing private negotiations."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import agent
from web_views import visual_world


class VisualNegotiationTests(unittest.TestCase):
    def world(self):
        world=agent.new_world('healthy');world['run_id']='visual-negotiation'
        world.update(phase='vendor_reply',case=dict(product='Laptop',vendor='CloudSoft Corp.',ask=9999),history=[
            dict(tick=12,role='vendor',title='Jawaban vendor',detail='private reason',meeting=dict(
                vendor='CloudSoft Corp.',round=1,vendorPosition=1,vendorTotal=4,
                event=dict(speaker='vendor',action='counter',amount=123456.78,reason='private reason',response_prediction=.98)))])
        world['tick']=12
        return world

    def test_guest_and_speaking_metadata_are_public_but_bids_are_private(self):
        state=visual_world(self.world())
        meeting=state['negotiation']
        self.assertEqual(meeting['vendor'],'CloudSoft Corp.')
        self.assertEqual(meeting['event'],dict(speaker='vendor',action='counter'))
        self.assertEqual(state['history'][0]['meeting'],meeting)
        self.assertIsNone(state['case'])
        encoded=json.dumps(state)
        for secret in ('123456.78','private reason','response_prediction','9999'):
            self.assertNotIn(secret,encoded)

    def test_active_meeting_survives_log_window_and_clears_after_negotiation(self):
        world=self.world()
        world['history']=[dict(tick=20,role='stock',title='Menunggu',detail='Wait')]
        self.assertEqual(visual_world(world)['negotiation']['vendor'],'CloudSoft Corp.')
        world['phase']='buyer'
        self.assertIsNone(visual_world(world)['negotiation'])

    def test_next_vendor_open_uses_next_vendor_instead_of_last_guest(self):
        world=self.world();world['phase']='vendor_open'
        world['case'].update(vendor_index=1,candidates=[{'name':'CloudSoft Corp.'},{'name':'TechMart Inc.'}])
        self.assertEqual(visual_world(world)['negotiation']['vendor'],'TechMart Inc.')

    def test_inspection_exposes_condition_without_quantities(self):
        world=self.world();world['phase']='receive'
        world['history']=[dict(tick=12,role='stock',title='Pemeriksaan barang',inspection=dict(
            vendor='TechMart Inc.',carrier='JNE',product='Laptop',state='inspected',ordered=9,accepted=7,damaged=2))]
        event=visual_world(world)['history'][0]
        self.assertEqual(event['inspection']['product'],'Laptop')
        self.assertIs(event['inspection']['damaged'],True)
        self.assertNotIn('ordered',event['inspection']);self.assertNotIn('accepted',event['inspection'])
