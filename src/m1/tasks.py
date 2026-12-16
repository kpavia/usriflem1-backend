from m1.models import (
    Receiver, OpRod, Bolt, BulletGuide,
    TriggerHousing, TriggerGuard, Trigger,
    Safety, Hammer, Cartouche, Follower
)


def get_op_rod(sn, maker):
    # Rows with a null serial bound (e.g. post-war rods dated by year_range_*
    # instead) never match an __lte/__gte comparison, so they're excluded here.
    rods = OpRod.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    )
    return [{
        'drawing_number': rod.drawing_number,
        'sn_range': f'{rod.starting_serial} - {rod.ending_serial}',
        'notes': rod.notes
    } for rod in rods]


def get_bolt(sn, maker):
    bolts = Bolt.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    )
    return [{
        'drawing_number': bolt.drawing_number,
        'sn_range': f'{bolt.starting_serial} - {bolt.ending_serial}'
    } for bolt in bolts]


def get_bullet_guide(sn, maker):
    b_guides = BulletGuide.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    )
    return [{
        'drawing_number': b.drawing_number,
        'sn_range': f'{b.starting_serial} - {b.ending_serial}',
        'notes': b.notes
    } for b in b_guides]


def get_cartouche(sn, maker):
    stock = Cartouche.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    ).first()
    if stock:
        return {
            'cartouche': stock.cartouche,
            'notes': stock.notes
        }
    return {}


def get_trigger_housing(sn, maker):
    housings = TriggerHousing.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    )
    if housings:
        return [
            {
                'drawing_number': housing.drawing_number,
                'notes': housing.notes
            } for housing in housings
        ]
    return []


def get_trigger_guards(sn, maker):
    guards = TriggerGuard.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    )
    if guards:
        return [
            {
                'drawing_number': guard.drawing_number,
                'notes': guard.notes
            } for guard in guards
        ]
    return []


def get_triggers(sn, maker):
    triggers = Trigger.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    )
    if triggers:
        return [{
            'drawing_number': trigger.drawing_number,
            'notes': trigger.notes
        } for trigger in triggers]
    return []


def get_safeties(sn, maker):
    safeties = Safety.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    )
    if safeties:
        return [{
            'drawing_number': safety.drawing_number,
            'notes': safety.notes
        } for safety in safeties]
    return []


def get_hammers(sn, maker):
    hammers = Hammer.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    )
    if hammers:
        return [{
            'drawing_number': hammer.drawing_number,
            'notes': hammer.notes
        } for hammer in hammers]
    return []


def get_followers(sn, maker):
    followers = Follower.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    )
    if followers:
        return [{
            'revision_number': follower.drawing_number,
            'notes': follower.notes
        } for follower in followers]
    return []


def rifle_data(data):
    sn = int(data.get('serial_number'))
    maker = data.get('maker')
    receiver = Receiver.objects.filter(
        maker=maker,
        starting_serial__lte=sn,
        ending_serial__gte=sn
    ).first()
    if receiver:
        rifle = {'month': receiver.month, 'year': receiver.year, 'sn': sn, 'maker': receiver.maker}
        rifle['op_rods'] = get_op_rod(sn, maker)
        rifle['bolts'] = get_bolt(sn, maker)
        rifle['bullet_guides'] = get_bullet_guide(sn, maker)
        rifle['stock'] = get_cartouche(sn, maker)
        rifle['trigger_housings'] = get_trigger_housing(sn, maker)
        rifle['trigger_guards'] = get_trigger_guards(sn, maker)
        rifle['triggers'] = get_triggers(sn, maker)
        rifle['safeties'] = get_safeties(sn, maker)
        rifle['hammers'] = get_hammers(sn, maker)
        rifle['followers'] = get_followers(sn, maker)
        return rifle
    return {}

