from visual.platforms import feed_box, scale_to_phone, CARD


def test_four_by_five_is_shown_whole_in_every_feed():
    for k in ("x", "ig", "bsky"):
        assert feed_box(2400, 3000, k)[2] == 0


def test_tall_recap_is_cropped_on_x_and_instagram_not_bluesky():
    assert feed_box(2400, 3364, "x")[2] > 0.04
    assert feed_box(2400, 3364, "ig")[2] > 0.04
    assert feed_box(2400, 3364, "bsky")[2] == 0


def test_card_minimum_font_reads_on_x():
    # a 16 px font on a 540 px card is about 9 pt in the X feed
    assert 16 * scale_to_phone(CARD["w"], "x") > 8
