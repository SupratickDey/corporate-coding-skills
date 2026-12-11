# Ruby and Rails Examples

## 1. Thin controller, policy and service object

```ruby
# frozen_string_literal: true

class RefundsController < ApplicationController
  def create
    order = current_tenant.orders.find(params[:order_id])   # tenant-scoped lookup
    authorize order, :refund?

    result = Refunds::Request.call(order: order, reason: refund_params[:reason], clock: Time)

    if result.success?
      render json: RefundSerializer.new(result.refund), status: :created
    else
      render json: problem(result.error), status: :conflict
    end
  end

  private

  def refund_params
    params.require(:refund).permit(:reason, :note)
  end
end
```

```ruby
# frozen_string_literal: true

module Refunds
  class Request
    Result = Data.define(:refund, :error) do
      def success? = error.nil?
    end

    REFUND_WINDOW = 30.days

    def self.call(...) = new(...).call

    def initialize(order:, reason:, clock:)
      @order = order
      @reason = reason
      @clock = clock
    end

    def call
      return Result.new(refund: nil, error: :refund_window_expired) if @order.placed_at < @clock.current - REFUND_WINDOW

      refund = Refund.transaction do
        payment = @order.payments.captured.lock.first!
        payment.refunds.create!(amount_minor: payment.refundable_amount_minor, reason: @reason, status: :requested)
      end
      Result.new(refund: refund, error: nil)
    end
  end
end
```

## 2. Model with validations backed by database constraints

```ruby
class Customer < ApplicationRecord
  belongs_to :tenant
  has_many :orders, dependent: :restrict_with_error

  normalizes :email, with: ->(email) { email.strip.downcase }
  validates :email, presence: true, uniqueness: { scope: :tenant_id }, format: { with: URI::MailTo::EMAIL_REGEXP }
end

class AddUniqueEmailToCustomers < ActiveRecord::Migration[8.0]
  disable_ddl_transaction!

  def change
    add_index :customers, %i[tenant_id email], unique: true, algorithm: :concurrently
  end
end
```

## 3. Avoiding N+1 and processing in batches

```ruby
# Bad: one query per order for the customer
Order.where(tenant: tenant).each { |o| puts o.customer.name }

# Good: eager load and stream in batches
Order.where(tenant: tenant).includes(:customer).find_each(batch_size: 1_000) do |order|
  ExportRow.write(order.id, order.customer.name)
end
```

## 4. Idempotent background job

```ruby
class SendInvoiceEmailJob < ApplicationJob
  queue_as :mailers
  retry_on Net::OpenTimeout, wait: :polynomially_longer, attempts: 5
  discard_on ActiveRecord::RecordNotFound

  def perform(invoice_id)
    invoice = Invoice.find(invoice_id)
    return if invoice.emailed_at.present?          # idempotent on retry

    InvoiceMailer.with(invoice: invoice).issued.deliver_now
    invoice.update!(emailed_at: Time.current)
  end
end
```

## 5. RSpec

```ruby
RSpec.describe Refunds::Request do
  let(:clock) { class_double(Time, current: Time.utc(2026, 12, 11)) }

  it "rejects refunds after 30 days" do
    order = create(:order, :paid, placed_at: Time.utc(2026, 11, 10))
    result = described_class.call(order: order, reason: "late", clock: clock)
    expect(result.error).to eq(:refund_window_expired)
  end
end

RSpec.describe "POST /orders/:order_id/refunds", type: :request do
  it "returns 404 for another tenant's order" do
    other_order = create(:order)
    sign_in create(:user)
    post order_refunds_path(other_order), params: { refund: { reason: "late" } }, as: :json
    expect(response).to have_http_status(:not_found)
  end
end
```
