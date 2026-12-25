# What the disk image shows in the Finder. dmgbuild reads this file, see mac/package.sh.
import os

here = defines['here']
application = defines['app']

format = 'UDZO'
filesystem = 'HFS+'
files = [application]
symlinks = {'Applications': '/Applications'}
icon = os.path.join(here, 'voxtide.icns')
background = os.path.join(here, 'disk.png')  # disk@2x.png beside it is used on sharp screens.
window_rect = ((200, 160), (660, 468))  # The picture is 440 high, the title bar takes the rest.
default_view = 'icon-view'
show_status_bar = show_tab_view = show_toolbar = show_pathbar = show_sidebar = False
show_icon_preview = False
arrange_by = None
icon_size = 128
text_size = 13
icon_locations = {os.path.basename(application): (165, 195), 'Applications': (495, 195)}
