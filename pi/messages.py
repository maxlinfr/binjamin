"""Everything Binjamin says on his screen. Add lines freely: more variety = less habituation.

Each screen = a big HEADLINE + a smaller line under it. {item} = what he thinks it is.
Arrows are drawn by the screen (pointing at the right bin), so no arrow characters here.
Keep headlines short: the screen is 320x240.
"""

INSTRUCTIONS = 'show me some trash'
INSTRUCTIONS_SUB = 'one at a time, hold it up'

HEADLINES = {
    'loading': 'waking up...',
    'idle': INSTRUCTIONS,
    'noticed': 'ooh whatchu got',
    'examining': 'hmmm',
    'recycle': 'RECYCLE',
    'landfill': 'LANDFILL',
    'confused': 'LANDFILL?',
    'happy': 'W',
    'sad': 'bro.',
    'nottrash': 'NOT TRASH',
    'setup': "where's recycling?",
    'setup_done': 'RECYCLING',
}
SETUP_SUB = 'wave at me on that side'          # setup screen, before a hand is seen
SETUP_SUB_SEEN = '{item}? keep waving...'      # ...while a hand is on one side

# the smaller line under the headline: one is picked at random each time
LINES = {
    'loading': ['finding my glasses', 'booting hamster brain'],
    'idle': ['anyone got trash for me...', 'so bored. feed me trash', 'trash? anyone? pls', '*hamster noises*',
             'recycling is my passion', 'i was a hamster once. now i am this', INSTRUCTIONS_SUB],
    'noticed': ['hold it up hold it up', 'ooh ooh lemme see', 'is that trash?? for me??', 'nice and still...'],
    'nudge': ['hold it up to me!!', 'u gonna show me or...', 'come closer w the trash'],
    'examining': ['lemme see...', 'investigating...', 'zooming in...', 'thinking very hard'],
    'recycle': ['{item}', '{item}. GO GO'],
    'landfill': ['{item}', '{item}, sorry'],
    'confused': ['no clue lol', 'my brain hurts', 'when in doubt... landfill'],
    'happy': ['proud of u', 'ur a legend', 'the planet thanks u', 'yippee', '+1 {item} saved'],
    'sad': ['wrong bin :(', 'i told u', "i'm not mad. just disappointed", 'why would u do that'],
    'nottrash': ["that's ur {item}. keep it", "pls don't throw that away", "bro that's not trash"],
    'lost': ['hey come back', "wait where'd it go", 'hello??'],
    'bye': ['ok bye', 'see u', 'k bye then'],
    'setup_done': ["got it! it's on the {item}"],
    'setup_timeout': ['nobody told me, so same as last time'],
}

# headline color per state (R, G, B)
COLORS = {
    'recycle': (60, 230, 90),     # green, like the housing render
    'landfill': (225, 225, 225),
    'confused': (255, 205, 60),
    'happy': (255, 220, 60),
    'sad': (255, 80, 80),
    'nottrash': (255, 150, 40),
    'examining': (120, 200, 255),
    'setup_done': (60, 230, 90),
}
DEFAULT_COLOR = (255, 255, 255)
SUB_COLOR = (180, 180, 180)
