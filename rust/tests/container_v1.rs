use bdsn_core::{crc32, pack_five_symbols};

#[test]
fn crc32_iso_hdlc_check_vector() {
    assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
}

#[test]
fn packs_five_ternary_symbols() {
    assert_eq!(pack_five_symbols(&[-1, 0, 1, -1, 0]), Some(46));
    assert_eq!(pack_five_symbols(&[0, 0, 0, 0, 0]), Some(121));
    assert_eq!(pack_five_symbols(&[1, 1, 1, 1, 1]), Some(242));
    assert_eq!(pack_five_symbols(&[2, 0, 0, 0, 0]), None);
    assert_eq!(pack_five_symbols(&[0, 0]), None);
}
