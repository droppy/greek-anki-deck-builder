# Put the NEW (never-studied) cards of "Kids Math (Levels 1,2)" in a 2nd-grade order:
# every next-up level mixed through the queue, each one easy -> hard.
#
# Only the queue position of cards Anki has never shown is changed. Studied cards,
# their intervals, history and suspensions are not touched.
#
# Run AFTER importing kids_math_updated.apkg. In Anki press Ctrl+Shift+; (Debug
# Console), paste this line, then press Ctrl+Enter:
#   exec(open(r"Z:\!src\greek-anki\anki_reorder_kids_math.py", encoding="utf-8").read())
from aqt import mw

DECK = "Kids Math (Levels 1,2)"
ORDER = """
D$*W;-l/S* j3mC<]`NJ$ o8cbrX,pa| lpkN!dN[:i U|f<{SVe~ puyaD^1^[J C1:ir7q_x` r2?UfU0S$%
yWE]=iVP5M xSx1C|]i}, Cv#h<SNJT9 y?#llyL&c2 MlOODk_b@v ir;$,lHr:# j`2{wUK.=D P&Fb?/g~6|
v3$o[s]K+> {a)4DKr#( hCu$Ti*;oo ewgBOB)3G. D;C5A>^t@u E-RR1YLf<a CD@YIh;Ovy NndS6O,_*e
G5747B|li~ k0u,k*4{.1 zwn+2oW?G, le3qh<H.BG JR!~kJxZk) m9/xu)+CFp s6`{oXlRA) D!>Fou,n>e
FV[c(GeVS8 gh~Pum$FFv lf53e6im7$ hjwVvn{?B? h$zOXe)4G5 eQzd)Y)6b5 w%VS9je?2, F,4^<&,`}K
b$U?=$hW8r ukcVU$?T$p D53<vDtp[i B!FbmQi}lX O;qngs80HK KA[*fw7S&+ A31-bQvjry H~MO[h;[(=
N6v|22o1^! i0R1)XZo]# d&0hZ5T76] L,Gej+!0l] mo|Yl?<;|k G{9sKDQgEa Oeg0}n~jbH tfD5VxV3^<
N:f+!Hb5<c c~_GDeTM&8 lP9g@6BjyU pp&!cy;2<% E4,7Q+X]Yf J@q&Mcw5w, s1t|HQ%](? b;#d$$!j5c
M*6kFvqyDB q$[hT!PV9~ zX%h.{~ID7 O%XorGmOw- O*hXur$(Fc eQ:(2fCA0R jEY*rxjmuC rEzhc-|/P+
cX:Z96%$uF LH<%-CE{J~ n(}VKq!]dJ pO!WA_B[*$ hSY0l;AV(q BBi-NqN%?4 HDlt&qRh>* HTmh^4|#)Q
skPoz#v*Zi Mb)VTvJ.hc K:&i]0v:O_ MyW$`9/5a( oJaZQA3~<9 fBFMY=d|>m C}:Fr_K|;P J)Nh$?ghe]
OWzJ(yRo8m zyU/W7S&]4 Qkunb7S/.4 eYq;yLzX|[ v&m]&0yOKg A%}&k3EbEw mYCTicO[%T Af>K&cPQ%M
Oi$Q--T;aN e9,1]0b(ri p55I8p53/C J3iK_0oCJc JttYGD.Fy$ e:6vYp5zij z%+$-{@of$ q~1]H,#1B^
b;g/z!4=Dq tb0M|*IPMo y2T6]`J++. su(hsYiq$5 Q*TrQxE%qx xqO5tLF^Ry tV0y_D6?rn pyi~Xa,.>.
UImD#iH2) zu<gKq`hOC rfCS*l:iGQ ge-:0l+i-% DPPvO:O)v) DeXkhY}||T Kjf-eFj!hE k(l_~MGgfE
s8fFQ9p0v$ is7E3Ipo8h EO>Y3yzlih NIoYb(3M)w keGcF1ilH+ z2SNF/C]<x Oh_GY=IL!U np)Z{/!)})
Q+!-Ww^-ix ndEG5O%?qZ jDS)bmr9Vb M0fIV~E$_L MY[S@:v!qQ n6Bx(YqojM lt,9tRH:uG iEX&X->T2K
h}GZqU]KWi E}l{|Obx=, cpU)jj`?w* rXg{@Xrf48 h)4oW@-~?/ I5{yE_nz`| e.hesrjrzX lS&4wvY{br
nym`ybKrE+ HAB~di%ZSk GXuy,)rB9- B,v_9M+I4> GjSEIT@gT3 zf!JCT;TGG Pr`sZ<HQMh wN|NcM}*?1
0^rSpTB.J Bz]ZjMh);} D>`|zB0J0s Auz3-*VYLo wkZzeEP/n$ z[vH|KZy+? r<CCk<_mOr rMI:7D0]kM
t7U,aSA|39 k{PtXK/PP/ ydY.EI3ebo i:)&uD~!// CV4rU/,6Sf BZILEoG+y6 fkd$(~$V![ tazv,[l{E&
s~hBIjH}SZ e?m:h|6/dC rvX9Fry-#h NXZO$a?#BT FP9_7EQfxw LwwecWu&$w vqZRNgGs|l qERzjuYRU^
u&t_|bv@z^ K[-C_r.jGq Mkm/pKzldQ rQ#:?i-gH! F>}t@I,gRJ bO?s/?Cv_8 Cq`2$)/EF? qRCTn_P%D/
nD(!pQ4x_5 PjNV2J&@[* B_usp(*]9e m<B/<Ls$;, F_yJs#i{Y[ QG>9j.R;7! N{L-R$1]Tm x1#GC&Leqk
g?l.uC,}Oz mSr/?IOtsw w+qn$x>vw[ queVA3y-O} mz.0VrRSI; H>{Ya>$:`6 o}stn@`[u$ i130,qWQu_
LvA]q75u8( Jf)*cUtVy, Re[ee=E.g? H:TRz~r>!c MA-sSAafK> FLX5*uWirm Ct(F.kQ*`J l+%Yn[<Nn8
p$NA+S:6|& O!1g.?N@_2 hV@!h05AGt bU?|%t:O3) dnd(XA@e)) P2r?*IS+uB i2{>prdhN[ z-Uon6l)CY
ME;m{{.}<} DAW-I<=*7r yXt&Lc~`9u q02i<jI>f8 nhuI&9Rw~d u{]mad4?P[ vCAr~MVw7j N.SI$0tr=!
KL~rYj$?f* v:Wfk8J7^I lQKKn(FQBf q8t~Q{-SFU hGz*<x:QC> DVgO&f0H?I G2|q,Xuoj{ Jfe$kiYaO*
Qo)R2(SAl; QxUs1LuZet IRI#PPpY;! t*G28.v0># d6g%UMEvac C3.63PfCP@ NWh4JWd1}9 s:exiyEGvq
G4b41|3dl) nV4wO&M5Y+ G8bcpR#E48 GYhzL3Uvu% mt:)>:4~.T F`B9GG(dmr fc?</`^5O- b|hF,ResEz
I`l+Ik0ho2 rY$V5)dli. rwS!iC~<?w f{m4PM5u^! vZ1/*c/^LT zR2Q3baXBF e1vM9J^1e7 hE^d_[tl(Q
zlojH2aq/$ vG=U2n/8t< dnbdno5GrG D}6tC`I)X4 Bfm%ImF-5Y KH{`zmmnNP Dq-2^<a<#C Hhcjl],GE=
dW817+yw;t qp?>{rZAwu Qeh(a7NVzY JZrvKmh}F( yR%5*7lyLB G;KYnT6(XL jaJSA5/^MJ KJ).iq3*6q
Qa~{Z~ca.` OK+~E*5gA] s_4h`Xl2zJ b)bxD6xbg^ h87>>d~3>r cyo6]RG4Q} i;*Z}?bKem hG,#-X@12e
z0rFxO=iXk m..8s~s=B{ mo^D{}fdFg fk9x*h/}+u MLaZJC/k}L qcw?$L=*r* r!i*Ve4v6+ zV-g`6X~C8
OT_RhET=Kq Qy&J%}`NH; h+RyL0!#*D m/>3uKMs[f pSJl:4FF]e Mqu?8F;jM! qh9:D7iI/k beA;AU]$Nc
w@l69@9|8= GOw^+W<!4! mNGg<>?wl4 mACJGoN3FG rIopPYaxM< I3WX64R694 vYO5N[lHb[ eg{pfj>pAx
z[|p2hc8.T G6HjH0L2?} G.^=PgN3{6 eITfa]/e#S KbkPJ@.m|S uXmEzx%e=/ p6F/pBnJsb Pjn%ghUO5N
vO!g]-~kDp jXC_Wb+OV+ J-<`iQ!A0h HEL&gOERFG Gku3TD0sPY A?NDasStfe HJjm^18a5C QL&=CbDj3T
Dj&Zb%7YlE On_#t0|lzM oB5$Rt]tGh PKvkT$H6xu tkMCYAGmGx h{s*[JR_Sm c0t%fpB@?C E>H#N&S,C&
bgo:$0t79} GqbE~6Ics- qnteN!}+To b7MMGnQ=%j q-mUP[n2nM ts(5@s,iel up;yXIpAMM M,*kp7V]]@
IE?6Q3wA%O E!y&xBNnTz J|FcIX+d6H t-)GEymap; sJYM%^8o|h bL_fcy%C9X vF#n`8jb*) lVb%Cr32av
LHC*+_#CtB K@Wjz`$7Tu MbIlLT53sg n0Z7zfOXA& BO}YoC;;Vq zPKw!8X(9n cgt/=c.}{H jspehin2D-
CJ}_MsY,,} y)W?{[T>2D oqC&!!b^U% i$)4s+)@_t M-9~aW0/Y. Lj!wb~?{Z} PKyvXt9bns pw8EULcPF*
BqVKnpa]4% k[Ml:/hQL< P!{&:$Aj~I C.>ANu0Kfh C]FXhdk8_u LQS$v7xAPw Mi.LC9;h._ G2lG_n~TlS
OS%f9P>5+b iHjmIh-F-$ yW}A?ut[Xn n,/l!iMFD@ JX4.;,Bd*P z`I!.tQ_p} y0STSJY(-h kFo(a1^?n=
s3^v#d/Pzt V)clx.k*v wi2E)kVr*I VRy=j?;@ s3$;XHM<|f n<PnM8e>JT urt,S`1T`l svq/#nf=VJ
MKCQcr_ty0
""".split()

col = mw.col
did = col.decks.id_for_name(DECK)
if not did:
    raise SystemExit(f"Deck {DECK!r} not found; nothing changed.")
# Search by deck name, then check every card in Python too: in Anki 26.8 a
# "did:<id> is:new" search ignores the is:new part and returns studied cards.
cards = [col.get_card(cid) for cid in col.find_cards(f'"deck:{DECK}"')]
cards = [c for c in cards if c.did == did]
in_deck = {c.note().guid for c in cards}
absent = [g for g in ORDER if g not in in_deck]
if absent:
    raise SystemExit(
        f"{len(absent)} planned cards are not in the deck yet. "
        "Import kids_math_updated.apkg first; nothing changed."
    )
pos = {g: i for i, g in enumerate(ORDER)}
new_cards = [c for c in cards if c.type == 0 and c.reps == 0]  # never shown to the kid
listed = sorted((c for c in new_cards if c.note().guid in pos), key=lambda c: pos[c.note().guid])
others = [c for c in new_cards if c.note().guid not in pos]
for i, c in enumerate(listed + others):  # unplanned new cards go after, never before
    c.due = i
col.update_cards(listed + others)
print(f"Done: {len(listed)} new cards put in order, {len(others)} other new cards placed after them.")
print("Click Decks to refresh.")
