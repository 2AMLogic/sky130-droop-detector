v {xschem version=3.4.7 file_version=1.2
}
G {}
K {}
V {}
S {}
E {}
C {devices/ipin.sym} -200 100 0 0 {name=p1 lab=live_in}
C {devices/ipin.sym} -200 140 0 0 {name=p2 lab=clr}
C {devices/iopin.sym} -200 180 0 0 {name=p3 lab=vdd33}
C {devices/iopin.sym} -200 220 0 0 {name=p4 lab=gnd}
C {devices/opin.sym} -200 260 0 0 {name=p5 lab=live}
C {devices/opin.sym} -200 300 0 0 {name=p6 lab=sticky}
C {sky130_fd_pr/res_xhigh_po_1p41.sym} 0 0 0 0 {name=R1 L=1150 model=res_xhigh_po_1p41 spiceprefix=X mult=1}
C {devices/lab_pin.sym} 0 -30 0 0 {name=p103 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 0 30 0 0 {name=p104 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} -20 0 0 0 {name=p105 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/res_xhigh_po_1p41.sym} 120 0 0 0 {name=R2 L=1165 model=res_xhigh_po_1p41 spiceprefix=X mult=1}
C {devices/lab_pin.sym} 120 -30 0 0 {name=p106 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 120 30 0 0 {name=p107 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 100 0 0 0 {name=p108 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/res_xhigh_po_1p41.sym} 240 0 0 0 {name=R3 L=850 model=res_xhigh_po_1p41 spiceprefix=X mult=1}
C {devices/lab_pin.sym} 240 -30 0 0 {name=p109 sig_type=std_logic lab=ns}
C {devices/lab_pin.sym} 240 30 0 0 {name=p110 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 220 0 0 0 {name=p111 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 360 0 0 0 {name=M1 L=1 W=20 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 380 -30 0 0 {name=p112 sig_type=std_logic lab=vcl}
C {devices/lab_pin.sym} 340 0 0 0 {name=p113 sig_type=std_logic lab=vrep}
C {devices/lab_pin.sym} 380 30 0 0 {name=p114 sig_type=std_logic lab=ns}
C {devices/lab_pin.sym} 380 0 0 0 {name=p115 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 480 0 0 0 {name=M2 L=1 W=20 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 500 -30 0 0 {name=p116 sig_type=std_logic lab=nb}
C {devices/lab_pin.sym} 460 0 0 0 {name=p117 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 500 30 0 0 {name=p118 sig_type=std_logic lab=ns}
C {devices/lab_pin.sym} 500 0 0 0 {name=p119 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 600 0 0 0 {name=M3 L=20 W=1.75 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 620 -30 0 0 {name=p120 sig_type=std_logic lab=vlim}
C {devices/lab_pin.sym} 580 0 0 0 {name=p121 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 620 30 0 0 {name=p122 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 620 0 0 0 {name=p123 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 720 0 0 0 {name=M4 L=0.5 W=40 nf=1 mult=4 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 740 -30 0 0 {name=p124 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 700 0 0 0 {name=p125 sig_type=std_logic lab=vcl}
C {devices/lab_pin.sym} 740 30 0 0 {name=p126 sig_type=std_logic lab=vlim}
C {devices/lab_pin.sym} 740 0 0 0 {name=p127 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/cap_mim_m3_1.sym} 840 0 0 0 {name=C1 model=cap_mim_m3_1 W=20 L=20 MF=4 spiceprefix=X}
C {devices/lab_pin.sym} 840 -30 0 0 {name=p128 sig_type=std_logic lab=vlim}
C {devices/lab_pin.sym} 840 30 0 0 {name=p129 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/cap_mim_m3_1.sym} 960 0 0 0 {name=C3 model=cap_mim_m3_1 W=20 L=20 MF=4 spiceprefix=X}
C {devices/lab_pin.sym} 960 -30 0 0 {name=p130 sig_type=std_logic lab=vlim}
C {devices/lab_pin.sym} 960 30 0 0 {name=p131 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/cap_mim_m3_1.sym} 1080 0 0 0 {name=C2 model=cap_mim_m3_1 W=20 L=20 MF=1 spiceprefix=X}
C {devices/lab_pin.sym} 1080 -30 0 0 {name=p132 sig_type=std_logic lab=vcl}
C {devices/lab_pin.sym} 1080 30 0 0 {name=p133 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/cap_mim_m3_1.sym} 1200 0 0 0 {name=C4 model=cap_mim_m3_1 W=20 L=20 MF=1 spiceprefix=X}
C {devices/lab_pin.sym} 1200 -30 0 0 {name=p134 sig_type=std_logic lab=vcl}
C {devices/lab_pin.sym} 1200 30 0 0 {name=p135 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 360 240 0 0 {name=M23 L=1 W=20 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 380 210 0 0 {name=p136 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 340 240 0 0 {name=p137 sig_type=std_logic lab=nb}
C {devices/lab_pin.sym} 380 270 0 0 {name=p138 sig_type=std_logic lab=nb}
C {devices/lab_pin.sym} 380 240 0 0 {name=p139 sig_type=std_logic lab=vdd33}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 480 240 0 0 {name=M24 L=1 W=20 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 500 210 0 0 {name=p140 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 460 240 0 0 {name=p141 sig_type=std_logic lab=nb}
C {devices/lab_pin.sym} 500 270 0 0 {name=p142 sig_type=std_logic lab=vcl}
C {devices/lab_pin.sym} 500 240 0 0 {name=p143 sig_type=std_logic lab=vdd33}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 840 420 0 0 {name=M5 L=0.5 W=8 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 860 390 0 0 {name=p31 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 820 420 0 0 {name=p32 sig_type=std_logic lab=live_in}
C {devices/lab_pin.sym} 860 450 0 0 {name=p33 sig_type=std_logic lab=sb}
C {devices/lab_pin.sym} 860 420 0 0 {name=p34 sig_type=std_logic lab=vdd33}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 840 560 0 0 {name=M6 L=0.5 W=4 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 860 530 0 0 {name=p35 sig_type=std_logic lab=sb}
C {devices/lab_pin.sym} 820 560 0 0 {name=p36 sig_type=std_logic lab=live_in}
C {devices/lab_pin.sym} 860 590 0 0 {name=p37 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 860 560 0 0 {name=p38 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 960 420 0 0 {name=M7 L=0.5 W=2 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 980 390 0 0 {name=p39 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 940 420 0 0 {name=p40 sig_type=std_logic lab=clr}
C {devices/lab_pin.sym} 980 450 0 0 {name=p41 sig_type=std_logic lab=rb}
C {devices/lab_pin.sym} 980 420 0 0 {name=p42 sig_type=std_logic lab=vdd33}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 960 560 0 0 {name=M8 L=0.5 W=1 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 980 530 0 0 {name=p43 sig_type=std_logic lab=rb}
C {devices/lab_pin.sym} 940 560 0 0 {name=p44 sig_type=std_logic lab=clr}
C {devices/lab_pin.sym} 980 590 0 0 {name=p45 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 980 560 0 0 {name=p46 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1080 420 0 0 {name=M9 L=0.5 W=2 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1100 390 0 0 {name=p47 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 1060 420 0 0 {name=p48 sig_type=std_logic lab=sb}
C {devices/lab_pin.sym} 1100 450 0 0 {name=p49 sig_type=std_logic lab=q}
C {devices/lab_pin.sym} 1100 420 0 0 {name=p50 sig_type=std_logic lab=vdd33}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1200 420 0 0 {name=M10 L=0.5 W=2 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1220 390 0 0 {name=p51 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 1180 420 0 0 {name=p52 sig_type=std_logic lab=qb}
C {devices/lab_pin.sym} 1220 450 0 0 {name=p53 sig_type=std_logic lab=q}
C {devices/lab_pin.sym} 1220 420 0 0 {name=p54 sig_type=std_logic lab=vdd33}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1080 560 0 0 {name=M11 L=0.5 W=2 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1100 530 0 0 {name=p55 sig_type=std_logic lab=q}
C {devices/lab_pin.sym} 1060 560 0 0 {name=p56 sig_type=std_logic lab=sb}
C {devices/lab_pin.sym} 1100 590 0 0 {name=p57 sig_type=std_logic lab=n_q}
C {devices/lab_pin.sym} 1100 560 0 0 {name=p58 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1200 560 0 0 {name=M12 L=0.5 W=2 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1220 530 0 0 {name=p59 sig_type=std_logic lab=n_q}
C {devices/lab_pin.sym} 1180 560 0 0 {name=p60 sig_type=std_logic lab=qb}
C {devices/lab_pin.sym} 1220 590 0 0 {name=p61 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 1220 560 0 0 {name=p62 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1320 420 0 0 {name=M13 L=0.5 W=2 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1340 390 0 0 {name=p63 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 1300 420 0 0 {name=p64 sig_type=std_logic lab=rb}
C {devices/lab_pin.sym} 1340 450 0 0 {name=p65 sig_type=std_logic lab=qb}
C {devices/lab_pin.sym} 1340 420 0 0 {name=p66 sig_type=std_logic lab=vdd33}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1440 420 0 0 {name=M14 L=0.5 W=2 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1460 390 0 0 {name=p67 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 1420 420 0 0 {name=p68 sig_type=std_logic lab=q}
C {devices/lab_pin.sym} 1460 450 0 0 {name=p69 sig_type=std_logic lab=qb}
C {devices/lab_pin.sym} 1460 420 0 0 {name=p70 sig_type=std_logic lab=vdd33}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1320 560 0 0 {name=M15 L=0.5 W=2 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1340 530 0 0 {name=p71 sig_type=std_logic lab=qb}
C {devices/lab_pin.sym} 1300 560 0 0 {name=p72 sig_type=std_logic lab=rb}
C {devices/lab_pin.sym} 1340 590 0 0 {name=p73 sig_type=std_logic lab=n_qb}
C {devices/lab_pin.sym} 1340 560 0 0 {name=p74 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1440 560 0 0 {name=M16 L=0.5 W=2 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1460 530 0 0 {name=p75 sig_type=std_logic lab=n_qb}
C {devices/lab_pin.sym} 1420 560 0 0 {name=p76 sig_type=std_logic lab=q}
C {devices/lab_pin.sym} 1460 590 0 0 {name=p77 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 1460 560 0 0 {name=p78 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1560 420 0 0 {name=M17 L=0.5 W=2 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1580 390 0 0 {name=p79 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 1540 420 0 0 {name=p80 sig_type=std_logic lab=q}
C {devices/lab_pin.sym} 1580 450 0 0 {name=p81 sig_type=std_logic lab=qn}
C {devices/lab_pin.sym} 1580 420 0 0 {name=p82 sig_type=std_logic lab=vdd33}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1560 560 0 0 {name=M18 L=0.5 W=1 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1580 530 0 0 {name=p83 sig_type=std_logic lab=qn}
C {devices/lab_pin.sym} 1540 560 0 0 {name=p84 sig_type=std_logic lab=q}
C {devices/lab_pin.sym} 1580 590 0 0 {name=p85 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 1580 560 0 0 {name=p86 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1680 840 0 0 {name=M19 L=0.5 W=8 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1700 810 0 0 {name=p87 sig_type=std_logic lab=vlim}
C {devices/lab_pin.sym} 1660 840 0 0 {name=p88 sig_type=std_logic lab=sb}
C {devices/lab_pin.sym} 1700 870 0 0 {name=p89 sig_type=std_logic lab=live}
C {devices/lab_pin.sym} 1700 840 0 0 {name=p90 sig_type=std_logic lab=vlim}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1680 980 0 0 {name=M20 L=0.5 W=2 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1700 950 0 0 {name=p91 sig_type=std_logic lab=live}
C {devices/lab_pin.sym} 1660 980 0 0 {name=p92 sig_type=std_logic lab=sb}
C {devices/lab_pin.sym} 1700 1010 0 0 {name=p93 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 1700 980 0 0 {name=p94 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1800 840 0 0 {name=M21 L=0.5 W=8 nf=1 mult=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1820 810 0 0 {name=p95 sig_type=std_logic lab=vlims}
C {devices/lab_pin.sym} 1780 840 0 0 {name=p96 sig_type=std_logic lab=qn}
C {devices/lab_pin.sym} 1820 870 0 0 {name=p97 sig_type=std_logic lab=sticky}
C {devices/lab_pin.sym} 1820 840 0 0 {name=p98 sig_type=std_logic lab=vlims}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1800 980 0 0 {name=M22 L=0.5 W=2 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1820 950 0 0 {name=p99 sig_type=std_logic lab=sticky}
C {devices/lab_pin.sym} 1780 980 0 0 {name=p100 sig_type=std_logic lab=qn}
C {devices/lab_pin.sym} 1820 1010 0 0 {name=p101 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 1820 980 0 0 {name=p102 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 600 160 0 0 {name=M26 L=20 W=0.5 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 620 130 0 0 {name=p144 sig_type=std_logic lab=vrep}
C {devices/lab_pin.sym} 580 160 0 0 {name=p145 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 620 190 0 0 {name=p146 sig_type=std_logic lab=nr1}
C {devices/lab_pin.sym} 620 160 0 0 {name=p147 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 720 160 0 0 {name=M25 L=0.5 W=10 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 740 130 0 0 {name=p148 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 700 160 0 0 {name=p149 sig_type=std_logic lab=vcl}
C {devices/lab_pin.sym} 740 190 0 0 {name=p150 sig_type=std_logic lab=vrep}
C {devices/lab_pin.sym} 740 160 0 0 {name=p151 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 600 320 0 0 {name=M28 L=20 W=0.5 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 620 290 0 0 {name=p160 sig_type=std_logic lab=vlims}
C {devices/lab_pin.sym} 580 320 0 0 {name=p161 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 620 350 0 0 {name=p162 sig_type=std_logic lab=ns_s1}
C {devices/lab_pin.sym} 620 320 0 0 {name=p163 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 720 320 0 0 {name=M27 L=0.5 W=10 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 740 290 0 0 {name=p164 sig_type=std_logic lab=vdd33}
C {devices/lab_pin.sym} 700 320 0 0 {name=p165 sig_type=std_logic lab=vcl}
C {devices/lab_pin.sym} 740 350 0 0 {name=p166 sig_type=std_logic lab=vlims}
C {devices/lab_pin.sym} 740 320 0 0 {name=p167 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/cap_mim_m3_1.sym} 840 320 0 0 {name=C5 model=cap_mim_m3_1 W=20 L=20 MF=4 spiceprefix=X}
C {devices/lab_pin.sym} 840 290 0 0 {name=p168 sig_type=std_logic lab=vlims}
C {devices/lab_pin.sym} 840 350 0 0 {name=p169 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/cap_mim_m3_1.sym} 960 320 0 0 {name=C6 model=cap_mim_m3_1 W=20 L=20 MF=4 spiceprefix=X}
C {devices/lab_pin.sym} 960 290 0 0 {name=p170 sig_type=std_logic lab=vlims}
C {devices/lab_pin.sym} 960 350 0 0 {name=p171 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 360 1080 0 0 {name=M29 L=20 W=0.5 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 380 1050 0 0 {name=p300 sig_type=std_logic lab=nr1}
C {devices/lab_pin.sym} 340 1080 0 0 {name=p301 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 380 1110 0 0 {name=p302 sig_type=std_logic lab=nr2}
C {devices/lab_pin.sym} 380 1080 0 0 {name=p303 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 600 1080 0 0 {name=M30 L=20 W=0.5 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 620 1050 0 0 {name=p304 sig_type=std_logic lab=nr2}
C {devices/lab_pin.sym} 580 1080 0 0 {name=p305 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 620 1110 0 0 {name=p306 sig_type=std_logic lab=nr3}
C {devices/lab_pin.sym} 620 1080 0 0 {name=p307 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 840 1080 0 0 {name=M31 L=20 W=0.5 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 860 1050 0 0 {name=p308 sig_type=std_logic lab=nr3}
C {devices/lab_pin.sym} 820 1080 0 0 {name=p309 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 860 1110 0 0 {name=p310 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 860 1080 0 0 {name=p311 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 360 1240 0 0 {name=M32 L=20 W=0.5 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 380 1210 0 0 {name=p312 sig_type=std_logic lab=ns_s1}
C {devices/lab_pin.sym} 340 1240 0 0 {name=p313 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 380 1270 0 0 {name=p314 sig_type=std_logic lab=ns_s2}
C {devices/lab_pin.sym} 380 1240 0 0 {name=p315 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 600 1240 0 0 {name=M33 L=20 W=0.5 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 620 1210 0 0 {name=p316 sig_type=std_logic lab=ns_s2}
C {devices/lab_pin.sym} 580 1240 0 0 {name=p317 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 620 1270 0 0 {name=p318 sig_type=std_logic lab=ns_s3}
C {devices/lab_pin.sym} 620 1240 0 0 {name=p319 sig_type=std_logic lab=gnd}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 840 1240 0 0 {name=M34 L=20 W=0.5 nf=1 mult=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 860 1210 0 0 {name=p320 sig_type=std_logic lab=ns_s3}
C {devices/lab_pin.sym} 820 1240 0 0 {name=p321 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 860 1270 0 0 {name=p322 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 860 1240 0 0 {name=p323 sig_type=std_logic lab=gnd}
