"""Independent detail-page SKU result types; no database or image-search integration."""
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Specification:
    position: int
    field: str
    value: str | None
    name: str | None = None


@dataclass(frozen=True)
class Sku:
    sku_id: str
    specifications: list[Specification]
    spec_id: str | None = None


    price: str | None = None
    currency: str | None = None
    price_source: str | None = None
    price_basis: str | None = None
    # 可订购库存（tradeModel.skuMap[].canBookCount）；未取到或有冲突为 None，表示未知。
    stock: int | None = None
    sale_count: int | None = None


@dataclass(frozen=True)
class SizeDimension:
    position: int
    field: str
    name: str
    values: list[str]


@dataclass(frozen=True)
class ColorSizes:
    color: Specification
    size_position: int
    size_field: str
    size_name: str
    values: list[str]


@dataclass(frozen=True)
class SpecificationImage:
    position: int
    field: str
    name: str | None
    value: str | None
    image_url: str | None = None


@dataclass(frozen=True)
class Fulfillment:
    limit_time_day: int | None = None
    limit_time_desc: str | None = None
    expect_send_hour: int | None = None
    expect_time_desc: str | None = None
    order_cnt_level_text: str | None = None
    delivery_service_name: str | None = None
    agree_delivery_hours: int | None = None
    offer_supply: str | None = None
    pre_sale_offer: bool | None = None
    pre_sell: bool | None = None
    only_n_processing_offer: bool | None = None
    stock_reserve_light_offer: bool | None = None
    stock_processing_light_offer: bool | None = None
    offer_support_online_trade: bool | None = None
    is_supply_stock_offer: bool | None = None
    is_supply_process_offer: bool | None = None
    is_cross_border_offer: bool | None = None
    fx_48h_pickup_assr: bool | None = None
    seven_days_refund: bool | None = None
    service_names: list[str] = field(default_factory=list)
    ease_buy_texts: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Logistics:
    location: str | None = None
    location_code: str | None = None
    location_division_code: str | None = None
    delivery_fee: str | None = None
    total_cost: float | None = None
    free_deliver_fee: bool | None = None
    marketing_free_postage: bool | None = None
    free_end_amount: float | None = None
    official_logistics: bool | None = None
    logistics_text: str | None = None


@dataclass(frozen=True)
class PieceWeight:
    sku_id: str | None = None
    weight: float | None = None
    length: float | None = None
    width: float | None = None
    height: float | None = None
    volume: float | None = None


@dataclass(frozen=True)
class Packaging:
    unit_weight: float | None = None
    pieces: list[PieceWeight] = field(default_factory=list)


@dataclass(frozen=True)
class Attribute:
    name: str
    value: str | None = None
    values: list[str] = field(default_factory=list)
    fid: str | None = None


@dataclass(frozen=True)
class TierPrice:
    begin_amount: int | None = None
    price: str | None = None


@dataclass(frozen=True)
class Trade:
    begin_amount: int | None = None
    can_booked_amount: int | None = None
    unit: str | None = None
    min_price: str | None = None
    max_price: str | None = None
    price_display: str | None = None
    sku_trade_supported: bool | None = None
    support_one_piece_retail: bool | None = None
    has_promotion: bool | None = None
    current_prices: list[TierPrice] = field(default_factory=list)
    support_mix: bool | None = None
    mix_amount: int | None = None
    mix_number: int | None = None
    mix_one_for_sale: bool | None = None
    consign_offer: bool | None = None
    has_consign_price: bool | None = None
    support_distribution: bool | None = None


@dataclass(frozen=True)
class Metrics:
    pay_order_30d: str | None = None
    sale_count: int | None = None
    favor_count: int | None = None
    uv_7d: int | None = None
    good_rate: float | None = None
    goods_grade: float | None = None


@dataclass
class SkuResult:
    product_id: str
    canonical_url: str
    status: str
    reason: str
    source: str = "detail_html"
    main_image: str | None = None
    skus: list[Sku] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    completeness: str = "unknown"
    seller_user_id: str | None = None
    seller_member_id: str | None = None
    specification_images: list[SpecificationImage] = field(default_factory=list)

    sizes: list[SizeDimension] = field(default_factory=list)
    color_sizes: list[ColorSizes] = field(default_factory=list)
    main_images: list[str] = field(default_factory=list)
    title: str | None = None
    detail_images: list[str] = field(default_factory=list)
    product_status: str | None = None
    offer_type: str | None = None
    top_category_id: str | None = None
    second_category_id: str | None = None
    leaf_category_id: str | None = None
    leaf_category_name: str | None = None
    create_date: int | None = None
    modify_date: int | None = None
    post_date: int | None = None
    expire_date: int | None = None
    video_url: str | None = None
    video_cover_url: str | None = None
    cross_border_risk_passed: bool | None = None
    company_name: str | None = None
    login_id: str | None = None
    winport_url: str | None = None
    card_type: str | None = None
    repeat_rate_3m: str | None = None
    service_score: str | None = None
    is_tp: bool | None = None
    is_slsj: bool | None = None
    is_industry_seller: bool | None = None
    is_factory_dealer: bool | None = None
    is_ease_buy_dealer: bool | None = None
    fulfillment: Fulfillment | None = None
    logistics: Logistics | None = None
    packaging: Packaging | None = None
    attributes: list[Attribute] = field(default_factory=list)
    trade: Trade | None = None
    metrics: Metrics | None = None

    @property
    def ok(self) -> bool:
        return self.status in {"success", "partial_success"} and bool(self.skus)

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["sku_count"] = len(self.skus)
        return result
