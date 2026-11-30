"""Capture verified facts for every agent execution, including parallel retail."""


class TurnMemory:
    def __init__(self, memory, world, roles):
        self.memory, self.world = memory, world
        self.recalled, self.actions = {}, {}
        if memory:
            for role in set(roles):
                rows = memory.recall(role, limit=1)
                if rows:
                    self.recalled[role] = rows[0]

    def capture(self, role, case, quantity=0, *, event_role=None, decision=None):
        if not self.memory:
            return
        world, case = self.world, case or {}
        if role == 'buyer':
            quantity = case.get('quantity',quantity)
        product = next((p for p in world['products'] if p['name'] == case.get('product')), None)
        event = next((e for e in world['history'] if e['tick'] == world['tick']
                      and e['role'] == (event_role or role)), {})
        facts = dict(day=world['day'], stock_units=product['units'] if product else None,
                     requested_units=case.get('planned_quantity',case.get('restock',quantity)),
                     queue_size=len(world['queue']), next_phase=world['phase'],
                     online_suppliers=sum(world.get('company_availability',{}).get(v,True) for v in world['suppliers']))
        if case.get('active_order_id'):
            facts['shipment_units'] = case.get('restock')
        if role == 'finance':
            facts.update(cash=world['cash'],restock_fund=world['fund'],reserved=world['reserved'])
        reason = ('Tawaran dinilai dari aturan harga dan kapasitas; rincian ada di portal perusahaan.' if event.get('meeting') else
                  'Opsi dibandingkan pada ongkir, kapasitas, ETA, dan tenggat.' if event.get('carrier_quote') else
                  event.get('detail') or f"Status {world['phase']} dari state terverifikasi.")
        self.actions.setdefault(role,[]).append(dict(subject=product['name'] if product else 'Distrik',
            facts=facts, decision=decision or event.get('title',world['phase']), reason=reason))

    def flush(self):
        if not self.memory:
            return
        for role, actions in self.actions.items():
            current = actions[-1]
            facts = dict(current['facts'])
            previous = self.recalled.get(role)
            if previous:
                facts['prior_tick'] = previous['tick']
                old_stock = previous['facts'].get('stock_units')
                if previous['subject'] == current['subject'] and old_stock is not None and facts['stock_units'] is not None:
                    facts['stock_delta'] = facts['stock_units'] - old_stock
            if len(actions) > 1:
                facts['actions'] = actions
            self.memory.remember(role,self.world['tick'],self.world['day'],current['subject'],
                                 facts,current['decision'],current['reason'])
